from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import joinedload
from sqlalchemy.orm.exc import NoResultFound
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.sqlite import insert
from flask_migrate import Migrate, upgrade
from alembic.runtime.migration import MigrationContext
from alembic.config import Config
from alembic.script import ScriptDirectory
from flask_login import UserMixin
from alembic import command
import os, sys
import shutil
import logging
import datetime
from constants import *
from utils import throttle
import titledb

# Retrieve main logger
logger = logging.getLogger('main')

db = SQLAlchemy()
migrate = Migrate()


def _titledb_signature():
    try:
        st = os.stat(TITLES_DB_FILE)
        return (st.st_dev, st.st_ino)
    except FileNotFoundError:
        return None


@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=30000")
    # op_dlc_hidden(name): a language pack in a language not chosen in Settings, left
    # out of the missing DLC (dlc_languages.py).
    try:
        import dlc_languages
        dbapi_connection.create_function('op_dlc_hidden', 1, dlc_languages.sql_hidden)
    except Exception:
        pass

    rows = cursor.execute("PRAGMA database_list").fetchall()
    main_path = next((r[2] for r in rows if r[1] == 'main'), None)
    is_main = bool(
        main_path and os.path.realpath(main_path) == os.path.realpath(DB_FILE)
    )
    if is_main:
        # Main-db only: titles.db is os.replace'd and read back through `mode=ro` connections,
        # and SQLite cannot open a WAL database read-only without an existing -shm. Keep the
        # schema qualifier too - unqualified, the pragma applies to attached databases as well.
        cursor.execute("PRAGMA main.journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    connection_record.info['is_main_db'] = is_main
    connection_record.info['titledb_signature'] = None
    cursor.close()


@event.listens_for(Engine, "checkout")
def _sync_titledb_attach(dbapi_connection, connection_record, connection_proxy):
    # Keep `titledb` ATTACH state in sync with the on-disk titles.db inode.
    # Handles two cases the connect-time ATTACH cannot: titles.db not yet
    # built when the connection was opened, and atomic replacement of
    # titles.db by another process (the new inode replaces the old one).
    info = connection_record.info
    if not info.get('is_main_db'):
        return
    current_sig = _titledb_signature()
    if current_sig == info.get('titledb_signature'):
        return
    cursor = dbapi_connection.cursor()
    try:
        if info.get('titledb_signature') is not None:
            cursor.execute("DETACH DATABASE titledb")
        if current_sig is not None:
            cursor.execute("ATTACH DATABASE ? AS titledb", (TITLES_DB_FILE,))
        info['titledb_signature'] = current_sig
    finally:
        cursor.close()

# Alembic functions
def get_alembic_cfg():
    cfg = Config(ALEMBIC_CONF)
    cfg.set_main_option("script_location", ALEMBIC_DIR)
    return cfg

def get_current_db_version():
    engine = create_engine(OWNFOIL_DB)
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            current_rev = context.get_current_revision()
            return current_rev or '0'
    finally:
        # Undisposed, this pool keeps a connection with titles.db ATTACHed for the whole
        # process, which can defeat the replace at the end of a titledb import on Windows.
        engine.dispose()
    
def create_db_backup():
    current_revision = get_current_db_version()
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f".backup_v{current_revision}_{timestamp}.db"
    backup_path = os.path.join(CONFIG_DIR, backup_filename)
    shutil.copy2(DB_FILE, backup_path)
    logger.info(f"Database backup created: {backup_path}")
    
def is_migration_needed():
    alembic_cfg = get_alembic_cfg()
    script = ScriptDirectory.from_config(alembic_cfg)
    latest_revision = script.get_current_head()
    current_revision = get_current_db_version()
    if current_revision != latest_revision:
        logger.info(f'Database migration needed, from {current_revision} to {latest_revision}')
        return True
    else:
        logger.info(f"Database version is up to date ({current_revision})")
        return False

def to_dict(db_results):
    return {c.name: getattr(db_results, c.name) for c in db_results.__table__.columns}

class Libraries(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    path = db.Column(db.String, unique=True, nullable=False)
    last_scan = db.Column(db.DateTime)

class Files(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    library_id = db.Column(db.Integer, db.ForeignKey('libraries.id', ondelete="CASCADE"), nullable=False, index=True)
    filepath = db.Column(db.String, unique=True, nullable=False)
    folder = db.Column(db.String)
    filename = db.Column(db.String, nullable=False)
    extension = db.Column(db.String)
    size = db.Column(db.Integer)
    compressed = db.Column(db.Boolean, default=False)
    multicontent = db.Column(db.Boolean, default=False)
    nb_content = db.Column(db.Integer, default=0)
    download_count = db.Column(db.Integer, default=0)
    identified = db.Column(db.Boolean, default=False)
    identification_type = db.Column(db.String)
    identification_error = db.Column(db.String)
    identification_attempts = db.Column(db.Integer, default=0)
    last_attempt = db.Column(db.DateTime, default=datetime.datetime.now)
    organized = db.Column(db.Boolean, default=False)
    signature_valid = db.Column(db.Boolean)
    hash_valid = db.Column(db.Boolean)
    hash_modified = db.Column(db.Boolean)
    verification_error = db.Column(db.String)
    verified_at = db.Column(db.DateTime)
    mtime = db.Column(db.Float)
    # When ownfoil first saw the file. Distinct from mtime, which a re-organize or a
    # copy rewrites - only this one can answer "recently added".
    added_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, index=True)
    # Kept on purpose (an older update wanted for its cheats, say): never deleted as an
    # old update, automatically or from Files > Outdated updates.
    keep = db.Column(db.Boolean, nullable=False, default=False, server_default='0')

    library = db.relationship('Libraries', backref=db.backref('files', lazy=True, cascade="all, delete-orphan"))

# Durable home of the title metadata that isn't downloaded: user-authored ('custom') and,
# later, extracted from the files themselves ('extract'). Sparse - a row only sets the
# fields that source knows about. titles.db is disposable and gets these projected into it
# on every rebuild, which is why they live here instead. Core table, not a model: it has
# no ORM relationships and its columns come from the titledb schema.
title_overrides = db.Table(
    'title_overrides', db.metadata,
    db.Column('id', db.String, primary_key=True),
    db.Column('source', db.String, primary_key=True),
    *titledb.schema.metadata_columns(),
)


def list_title_overrides(source):
    rows = db.session.execute(
        title_overrides.select().where(title_overrides.c.source == source)).all()
    return [dict(row._mapping) for row in rows]


def upsert_title_override(title_id, source, values):
    stmt = insert(title_overrides).values(id=title_id, source=source, **values)
    db.session.execute(stmt.on_conflict_do_update(
        index_elements=['id', 'source'], set_=values))
    db.session.commit()


def delete_title_override(title_id, source):
    """Delete an override row. Returns False when there was nothing to delete."""
    result = db.session.execute(title_overrides.delete().where(
        (title_overrides.c.id == title_id) & (title_overrides.c.source == source)))
    db.session.commit()
    return bool(result.rowcount)


class Titles(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title_id = db.Column(db.String, unique=True)
    have_base = db.Column(db.Boolean, default=False)
    up_to_date = db.Column(db.Boolean, default=False)
    complete = db.Column(db.Boolean, default=False)


class Media(db.Model):
    """One row per artwork slot (see Settings > Local artworks): which stored file
    fills a title's icon, banner, or one numbered screenshot. The file itself, and
    every rendition of it, lives on disk under constants.MEDIA_DIR - this table only
    names which filename currently fills which slot, and where it came from."""
    __tablename__ = 'media'

    id = db.Column(db.Integer, primary_key=True)
    title_id = db.Column(db.String, nullable=False, index=True)
    kind = db.Column(db.String, nullable=False)
    # 0 for the slots a title has one of; the array index for screenshots.
    position = db.Column(db.Integer, nullable=False, default=0)
    source = db.Column(db.String, nullable=False)
    source_url = db.Column(db.String)
    filename = db.Column(db.String, nullable=False)
    # The original's size; every rendition's size follows from it (see media.fit).
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    downloaded_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('title_id', 'kind', 'position',
                                          name='uq_media_slot'),)


def upsert_media(title_id, kind, position, *, source, source_url, filename, size):
    """Record the local copy filling one artwork slot, replacing whatever filled it
    before. `size` is the original's (width, height)."""
    values = {
        'source': source, 'source_url': source_url, 'filename': filename,
        'width': size[0], 'height': size[1],
        'downloaded_at': datetime.datetime.utcnow(),
    }
    stmt = insert(Media.__table__).values(
        title_id=title_id.upper(), kind=kind, position=position, **values)
    db.session.execute(stmt.on_conflict_do_update(
        index_elements=['title_id', 'kind', 'position'], set_=values))
    db.session.commit()


def get_title_media(title_ids):
    """{(title_id, kind, position): row} for the given titles, in one query - used to
    batch the lookup for a whole page of titles instead of one query per title."""
    ids = [t.upper() for t in title_ids]
    if not ids:
        return {}
    rows = db.session.execute(
        Media.__table__.select().where(Media.__table__.c.title_id.in_(ids))).all()
    return {(r.title_id, r.kind, r.position): r for r in rows}


def delete_media_slots(title_id, keep):
    """Drop this title's slots that are no longer filled, e.g. a screenshot list that
    shrank. `keep` is the (kind, position) pairs still wanted."""
    table = Media.__table__
    clause = table.c.title_id == title_id.upper()
    for kind, position in keep:
        clause &= ~((table.c.kind == kind) & (table.c.position == position))
    db.session.execute(table.delete().where(clause))
    db.session.commit()


def get_media_title_ids():
    """Every id the media table holds rows for."""
    rows = db.session.execute(db.select(Media.title_id).distinct()).all()
    return [r[0] for r in rows]


def get_media_files():
    """Every (kind, filename) a row names, which is what keeps a stored file alive."""
    rows = db.session.execute(db.select(Media.kind, Media.filename).distinct()).all()
    return {(r[0], r[1]) for r in rows}


def delete_media_for_titles(title_ids):
    """Drop every artwork row of these ids. Returns the number of rows deleted."""
    ids = [t.upper() for t in title_ids]
    if not ids:
        return 0
    result = db.session.execute(
        Media.__table__.delete().where(Media.__table__.c.title_id.in_(ids)))
    db.session.commit()
    return result.rowcount


# Association table for many-to-many relationship between Apps and Files.
# The composite PK indexes (app_id, file_id) left-to-right, so the explicit
# index on file_id is what makes back-link queries (WHERE file_id IN ...) fast.
app_files = db.Table('app_files',
    db.Column('app_id', db.Integer, db.ForeignKey('apps.id', ondelete="CASCADE"), primary_key=True),
    db.Column('file_id', db.Integer, db.ForeignKey('files.id', ondelete="CASCADE"), primary_key=True),
    db.Index('ix_app_files_file_id', 'file_id'),
)

class Apps(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title_id = db.Column(db.Integer, db.ForeignKey('titles.id', ondelete="CASCADE"), nullable=False, index=True)
    app_id = db.Column(db.String)
    app_version = db.Column(db.String)
    app_type = db.Column(db.String)
    owned = db.Column(db.Boolean, default=False)
    release_date = db.Column(db.String)
    display_version = db.Column(db.String)
    # The console firmware this base game or update needs, read from its own CNMT
    # (RequiredSystemVersion, a u32). Fills in where titledb's cnmts.json has none.
    required_system_version = db.Column(db.Integer)

    title = db.relationship('Titles', backref=db.backref('apps', lazy=True, cascade="all, delete-orphan"))
    files = db.relationship('Files', secondary=app_files, backref=db.backref('apps', lazy='select'))

    __table_args__ = (db.UniqueConstraint('app_id', 'app_version', name='uq_apps_app_version'),)

class Wishlist(db.Model):
    """A game a user wants: one row per user and title, shown first in Upcoming releases."""
    __tablename__ = 'wishlist'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    title_id = db.Column(db.String(16), nullable=False)
    added_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'title_id', name='uq_wishlist_user_title'),)

class Favorite(db.Model):
    """A game a user marked as a favourite: their own list, a Library filter of their own."""
    __tablename__ = 'favorite'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    title_id = db.Column(db.String(16), nullable=False)
    added_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'title_id', name='uq_favorite_user_title'),)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    admin_access = db.Column(db.Boolean)
    shop_access = db.Column(db.Boolean)
    backup_access = db.Column(db.Boolean)
    # Set by the user in My account (/account). Empty = not set / as the server says.
    console_firmware = db.Column(db.String(16), nullable=True)
    show_background_image = db.Column(db.Boolean, nullable=True)
    show_verification = db.Column(db.Boolean, nullable=True)
    # Accounts people make themselves (accounts.py). `email` holds only a verified
    # address; one waiting for its link is `pending_email`, a claim that blocks nobody.
    # `pending`: registered and waiting for that link - it can't sign in yet. `password`
    # is empty for an account made with Google until its owner sets one in My account.
    email = db.Column(db.String(254), nullable=True, unique=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False, server_default='0')
    pending_email = db.Column(db.String(254), nullable=True)
    # The user's own password for the save vault (vault.py), hashed; JKSV signs in with
    # the web user name and this. And their profile picture (My account): a gallery
    # avatar's id or an uploaded image's file name.
    vault_password = db.Column(db.String(200), nullable=True)
    avatar = db.Column(db.String(64), nullable=True)
    google_id = db.Column(db.String(64), nullable=True, unique=True)
    pending = db.Column(db.Boolean, nullable=False, default=False, server_default='0')
    # Collaborator: sees every admin page, changes nothing (auth.access_required lets
    # them read; writes, settings, services and backups stay with admins).
    collaborator_access = db.Column(db.Boolean, nullable=False, default=False, server_default='0')
    # My account: send me the server's notifications by email (needs a verified email and
    # the email channel on in Settings > Notifications).
    notify_email = db.Column(db.Boolean, nullable=False, default=False, server_default='0')
    # The language the user last used the web in: their notification emails are in it.
    language = db.Column(db.String(8), nullable=True)

    @property
    def is_admin(self):
        return self.admin_access

    @property
    def is_collaborator(self):
        return bool(self.collaborator_access) and not self.admin_access

    def can_view_admin(self):
        """Admins, and collaborators (who only look)."""
        return bool(self.admin_access) or self.is_collaborator

    def has_shop_access(self):
        return self.shop_access

    def has_backup_access(self):
        return self.backup_access
    
    def has_admin_access(self):
        return self.admin_access

    def has_access(self, access):
        if access == 'admin':
            return self.has_admin_access()
        elif access == 'shop':
            return self.has_shop_access()
        elif access == 'backup':
            return self.has_backup_access()

class Task(db.Model):
    __tablename__ = 'tasks'

    id = db.Column(db.Integer, primary_key=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=True)
    task_name = db.Column(db.String, nullable=False, index=True)
    status = db.Column(db.String, nullable=False, default='pending')
    completion_pct = db.Column(db.Integer, default=0)
    input_json = db.Column(db.Text, nullable=False, default='{}')
    input_hash = db.Column(db.String(64), nullable=False)
    output_json = db.Column(db.Text)
    exit_code = db.Column(db.Integer)
    error_message = db.Column(db.Text)
    run_after = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    worker_id = db.Column(db.Integer, nullable=True)

    children = db.relationship('Task', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')

    __table_args__ = (
        db.Index('ix_tasks_status_created', 'status', 'created_at'),
        db.Index('ix_tasks_parent_id', 'parent_id'),
    )


class DownloadEvent(db.Model):
    """One row per counted download (same 60s per file+client throttle as
    Files.download_count, so a console probing with Range requests or resuming isn't
    logged twice). The file's name and title are copied in, so the history still reads
    right after the file is deleted or renamed. Kept for good: only Stats > Downloads >
    Clear empties it."""
    __tablename__ = 'download_events'

    id = db.Column(db.Integer, primary_key=True)
    file_id = db.Column(db.Integer, db.ForeignKey('files.id', ondelete='SET NULL'), nullable=True)
    filename = db.Column(db.String, nullable=False)
    title_id = db.Column(db.String, index=True)
    app_type = db.Column(db.String)
    app_version = db.Column(db.String)
    size = db.Column(db.BigInteger)
    user = db.Column(db.String)
    client = db.Column(db.String, nullable=False)
    address = db.Column(db.String)
    downloaded_at = db.Column(db.DateTime, nullable=False, index=True,
                              default=datetime.datetime.utcnow)


# The longest period Stats > Downloads charts day by day (the history itself is kept
# for good).
DOWNLOAD_HISTORY_DAYS = 365


class OrganizeRun(db.Model):
    """One Organize run - a library pass, a scan's new files, a file organized on its own
    - with the moves it made (OrganizeMove), so it can be put back. Only the last
    ORGANIZE_RUNS_KEPT are kept."""
    __tablename__ = 'organize_runs'

    id = db.Column(db.Integer, primary_key=True)
    # What groups the moves of one run: the task that drove them (its top-level task).
    key = db.Column(db.String, nullable=False, unique=True)
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    undone_at = db.Column(db.DateTime, nullable=True)


class OrganizeMove(db.Model):
    """One file Organize moved: a game file (`file_id`) or a companion of one (its NFO,
    SFV, proof images - no file_id), from `old_path` to `new_path`."""
    __tablename__ = 'organize_moves'

    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.Integer, db.ForeignKey('organize_runs.id', ondelete='CASCADE'),
                       nullable=False, index=True)
    file_id = db.Column(db.Integer, nullable=True)
    old_path = db.Column(db.String, nullable=False)
    new_path = db.Column(db.String, nullable=False)
    moved_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    undone = db.Column(db.Boolean, nullable=False, default=False)


ORGANIZE_RUNS_KEPT = 10


class TaskHistory(db.Model):
    """One row per completed top-level operation (a scan, a verify pass, a titledb
    update, a manual action, ...) - not per individual file. A library scan or verify
    pass can spawn thousands of per-file tasks, and both `_try_complete_parent` and
    `execute_task` in worker.py already delete those the moment they're done, so
    without this there would be no lasting record that anything ever ran at all. Kept
    to a bounded, most-recent window - see prune_task_history() - since this is meant
    to answer "what happened recently and when," not to be a full audit log."""
    __tablename__ = 'task_history'

    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String, nullable=False)
    summary = db.Column(db.String, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=False, index=True)


class IgnoredEvent(db.Model):
    """File events the watcher should ignore (written by worker before move/delete)."""
    __tablename__ = 'ignored_events'
    id = db.Column(db.Integer, primary_key=True)
    src_path = db.Column(db.String, nullable=False)
    dest_path = db.Column(db.String, nullable=False, default='')


def add_ignored_event(src_path, dest_path=''):
    db.session.add(IgnoredEvent(src_path=src_path, dest_path=dest_path))
    db.session.commit()


def pop_ignored_event(src_path=None, dest_path=None):
    """Remove and return True if a matching ignored event exists."""
    query = IgnoredEvent.query
    if src_path is not None:
        query = query.filter_by(src_path=src_path)
    if dest_path is not None:
        query = query.filter_by(dest_path=dest_path)
    event = query.first()
    if event:
        db.session.delete(event)
        db.session.commit()
        return True
    return False


def pop_ignored_move_source(src_path):
    """The delete half of one of our own moves, seen on its own: some disks (network
    shares, polling observers) report a move as a delete and a separate create. Pops the
    move's mark and leaves one for its create half, returning the destination (or None
    when src_path is no move of ours)."""
    event = IgnoredEvent.query.filter(IgnoredEvent.src_path == src_path,
                                      IgnoredEvent.dest_path != '').first()
    if event is None:
        return None
    dest = event.dest_path
    db.session.delete(event)
    db.session.add(IgnoredEvent(src_path='', dest_path=dest))
    db.session.commit()
    return dest


class TempFile(db.Model):
    """A path a background task is actively writing that is not a library file yet."""
    __tablename__ = 'temp_files'
    id = db.Column(db.Integer, primary_key=True)
    filepath = db.Column(db.String, unique=True, nullable=False)


def add_temp_file(filepath):
    stmt = insert(TempFile).values(filepath=filepath).on_conflict_do_nothing()
    db.session.execute(stmt)
    db.session.commit()


def claim_temp_file(filepath):
    """Atomically mark a path in-progress; return True if this call inserted the mark."""
    stmt = insert(TempFile).values(filepath=filepath).on_conflict_do_nothing()
    result = db.session.execute(stmt)
    db.session.commit()
    return result.rowcount > 0


def remove_temp_file(filepath):
    TempFile.query.filter_by(filepath=filepath).delete()
    db.session.commit()


def is_temp_file(filepath):
    return TempFile.query.filter_by(filepath=filepath).first() is not None


def get_temp_file_paths():
    return {row.filepath for row in TempFile.query.all()}


def purge_temp_files():
    """Delete every temp file that is not commited."""
    for entry in TempFile.query.all():
        committed = Files.query.filter_by(filepath=entry.filepath).first()
        if committed is None and os.path.exists(entry.filepath):
            add_ignored_event(entry.filepath, '')  # our own deletion
            try:
                os.remove(entry.filepath)
                logger.info(f"Removed interrupted temp file: {entry.filepath}")
            except OSError:
                pop_ignored_event(src_path=entry.filepath, dest_path='')
        db.session.delete(entry)
    db.session.commit()


def init_db(app):
    # Before the ownfoil.db block: every main connection ATTACHes titles.db, and recreating it
    # while a connection holds it open is exactly what the file swap cannot survive.
    titledb.store.init_titledb()
    with app.app_context():
        # create or migrate database
        if "db" not in sys.argv:
            if not os.path.exists(DB_FILE):
                db.create_all()
                command.stamp(get_alembic_cfg(), "head")
                logger.info("Database created and stamped to the latest migration version.")
            else:
                logger.info('Checking database migration...')
                if is_migration_needed():
                    create_db_backup()
                    upgrade(directory=ALEMBIC_DIR)
                    logger.info("Database migration applied successfully.")

def file_exists_in_db(filepath):
    return Files.query.filter_by(filepath=filepath).first() is not None

def get_file_from_db(file_id):
    return Files.query.filter_by(id=file_id).first()

def create_file(library_id, filepath, file_info):
    """Insert a Files row from an already-fetched file_info dict. Returns the new row."""
    new_file = Files(
        filepath=filepath,
        library_id=library_id,
        folder=file_info["filedir"],
        filename=file_info["filename"],
        extension=file_info["extension"],
        size=file_info["size"],
        mtime=file_info["mtime"],
        compressed=file_info["compressed"],
    )
    db.session.add(new_file)
    db.session.commit()
    return new_file


def update_file_path(library, old_path, new_path):
    try:
        # Find the file entry in the database using the old_path
        file_entry = Files.query.filter_by(filepath=old_path).one()

        # Extract the new folder and filename from the new_path
        folder = os.path.dirname(new_path)
        filename = os.path.basename(new_path)

        # Update the file entry with the new path values
        file_entry.filename = filename
        file_entry.filepath = new_path
        file_entry.folder = folder
        
        # Commit the changes to the database
        db.session.commit()

    except NoResultFound:
        logger.warning(f"No file entry found for the path: {old_path}.")
    except IntegrityError:
        db.session.rollback()
        raise
    except Exception as e:
        db.session.rollback()  # Roll back the session in case of an error
        logger.error(f"An error occurred while updating the file path: {str(e)}")

def get_all_apps():
    apps_list = [
        {
            "id": app.id,
            "title_id": app.title.title_id,  # Access the actual title_id from Titles
            "app_id": app.app_id,
            "app_version": app.app_version,
            "app_type": app.app_type,
            "owned": app.owned
        }
        for app in Apps.query.options(db.joinedload(Apps.title)).all()  # Optimized with joinedload
    ]
    return apps_list

def get_filtered_files(content_filter=None) -> list:
    """Get files from database with optional content type filtering."""

    from constants import SHOP_EXTENSIONS
    # Consoles can't install a NUP (decrypted game): only the formats they take.
    shop_formats = db.func.lower(Files.extension).in_(SHOP_EXTENSIONS)
    if not content_filter:
        # No filter: get all files regardless of identification status
        query = Files.query.filter(shop_formats)
    else:
        query = Files.query.filter_by(identified=True).filter(shop_formats)

        if content_filter == 'multi':
            query = query.filter_by(multicontent=True)
        elif content_filter in APP_TYPE_FILTERS.keys():
            expected_type = APP_TYPE_FILTERS[content_filter]
            query = query.filter_by(multicontent=False).join(Files.apps).filter(Apps.app_type == expected_type)
    
    # Execute query and return files
    return query.all()

def get_shop_files():
    results = Files.query.all()
    shop_files = [{
        "id": file.id,
        "filename": file.filename,
        "size": file.size
    } for file in results]
    return shop_files

def get_libraries():
    return Libraries.query.all()

def add_library(library_path):
    stmt = insert(Libraries).values(path=library_path).on_conflict_do_nothing()
    db.session.execute(stmt)
    db.session.commit()

def get_library(library_id):
    return Libraries.query.filter_by(id=library_id).first()

def get_library_path(library_id):
    library_path = None
    library = Libraries.query.filter_by(id=library_id).first()
    if library:
        library_path = library.path
    return library_path

def get_library_id(library_path):
    library_id = None
    library = Libraries.query.filter_by(path=library_path).first()
    if library:
        library_id = library.id
    return library_id

def get_library_file_paths(library_id):
    return [file.filepath for file in Files.query.filter_by(library_id=library_id).all()]

def file_path_in_db(filepath):
    """One indexed lookup (filepath is unique), unlike `filepath in
    get_library_file_paths(...)`, which loads every path of the library."""
    return db.session.query(Files.id).filter_by(filepath=filepath).first() is not None

def set_library_scan_time(library_id, scan_time=None):
    library = get_library(library_id)
    library.last_scan = scan_time or datetime.datetime.now()
    db.session.commit()

def get_all_titles():
    return Titles.query.all()

def get_title(title_id):
    return Titles.query.filter_by(title_id=title_id).first()

def get_title_id_db_id(title_id):
    title = get_title(title_id)
    return title.id

def add_title_id_in_db(title_id):
    existing_title = Titles.query.filter_by(title_id=title_id).first()

    if not existing_title:
        try:
            new_title = Titles(title_id=title_id)
            db.session.add(new_title)
            db.session.commit()
        except Exception:
            # Another worker inserted the same title concurrently
            db.session.rollback()

def get_all_title_apps(title_id):
    title = Titles.query.options(joinedload(Titles.apps)).filter_by(title_id=title_id).first()
    return[to_dict(a)  for a in title.apps]

def get_app_by_id_and_version(app_id, app_version):
    """Get app entry for a specific app_id and version (unique due to constraint)"""
    return Apps.query.filter_by(app_id=app_id, app_version=app_version).first()

def add_file_to_app(app_id, app_version, file_id):
    """Add a file to an existing app using many-to-many relationship"""
    app = get_app_by_id_and_version(app_id, app_version)
    if app:
        file_obj = get_file_from_db(file_id)
        if file_obj and file_obj not in app.files:
            try:
                app.files.append(file_obj)
                app.owned = True
                db.session.commit()
            except Exception:
                # Another worker added the same file association concurrently
                db.session.rollback()
            return True
    return False

def reset_file_identification(file):
    """Clear identification state on a Files row so it will be re-identified."""
    file.identified = False
    file.identification_error = None
    file.identification_type = None
    file.identification_attempts = 0
    file.nb_content = 0
    file.multicontent = False
    # What it holds may change its name (a bundle read as its base game before): it is
    # organized again once identified.
    file.organized = False

def reset_file_verification(file):
    """Clear verification state on a Files row: the verdicts described the old bytes."""
    file.signature_valid = None
    file.hash_valid = None
    file.hash_modified = None
    file.verification_error = None
    file.verified_at = None

def verification_status(file):
    """The verification status of a Files row, given the row or its id."""
    from containers.verification import status_of
    if isinstance(file, int):
        file = db.session.get(Files, file)
    return status_of(file.signature_valid, file.hash_valid, file.hash_modified)

def remove_file_from_apps(file_id):
    """Remove a file from all apps that reference it and update owned status"""
    apps_updated = 0
    file_obj = get_file_from_db(file_id)
    
    if file_obj:
        # Snapshot the list — iterating file_obj.apps while removing mutates it
        associated_apps = list(file_obj.apps)

        for app in associated_apps:
            # Remove the file from the app's files relationship
            app.files.remove(file_obj)
            
            # Update owned status based on remaining files
            app.owned = len(app.files) > 0
            apps_updated += 1
            
            logger.debug(f"Removed file_id {file_id} from app {app.app_id} v{app.app_version}. Owned: {app.owned}")
        
        if apps_updated > 0:
            db.session.commit()
    
    return apps_updated

def has_owned_apps(title_id):
    """Check if a title has any owned apps"""
    title = get_title(title_id)
    if not title:
        return False
    
    owned_apps = Apps.query.filter_by(title_id=title.id, owned=True).first()
    return owned_apps is not None

def remove_titles_without_owned_apps():
    """Remove titles that have no owned apps."""
    titles_removed = 0
    for title in get_all_titles():
        if not has_owned_apps(title.title_id):
            logger.debug(f"Removing title {title.title_id} - no owned apps remaining")
            db.session.delete(title)
            titles_removed += 1
    if titles_removed:
        db.session.commit()
    return titles_removed

def _dir_prefix_like(dirpath):
    """LIKE pattern matching files directly or recursively under dirpath, escaping wildcards.
    Uses the host separator: stored filepaths come from the filesystem, so they are
    backslash-separated on Windows and a '/' pattern would match nothing there."""
    escaped = dirpath.rstrip('/' + os.sep).replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return escaped + os.sep.replace('\\', '\\\\') + '%'

def library_path_for(path):
    """The configured library root that contains `path` (longest match wins), or None."""
    norm = os.path.normpath(path)
    best = None
    for lib in Libraries.query.all():
        root = os.path.normpath(lib.path)
        if norm == root or norm.startswith(root.rstrip('/' + os.sep) + os.sep):
            if best is None or len(root) > len(os.path.normpath(best)):
                best = lib.path
    return best


def deletion_event_is_trustworthy(path, is_dir=False):
    """Whether a file watcher 'deleted' event for `path` reflects a real deletion rather
    than a disconnected disk / unreachable mount. The watcher reports an unplugged USB
    drive or a dropped network share exactly like a mass deletion - every file (or the
    library root itself) "disappears" - and acting on that wiped a whole library's
    identification/verification state. A genuine delete leaves the library root online
    and non-empty with the path itself really gone; anything else is left untouched so
    reconnecting and rescanning picks the files back up unchanged."""
    library_path = library_path_for(path)
    if library_path and _library_looks_offline(library_path):
        logger.warning(f"Ignoring delete event for '{path}': library '{library_path}' "
                       "looks offline (disk/mount disconnected?) - keeping tracked state.")
        return False
    if os.path.lexists(path):
        # Re-created or still reachable: not a deletion (is_dir kept for clarity at call sites).
        return False
    return True


def delete_files_under_dir(dirpath):
    """Delete all library files under a directory (folder moved out/removed). Returns count."""
    files = Files.query.filter(Files.filepath.like(_dir_prefix_like(dirpath), escape='\\')).all()
    for f in files:
        remove_file_from_apps(f.id)
        db.session.delete(f)
    db.session.commit()
    return len(files)

def delete_file_by_filepath(filepath):
    try:
        # Find file with the given filepath
        file_to_delete = Files.query.filter_by(filepath=filepath).one()
        file_id = file_to_delete.id
        
        # Update Apps table before deleting file
        apps_updated = remove_file_from_apps(file_id)
        
        # Delete file
        db.session.delete(file_to_delete)
        
        # Commit the changes
        db.session.commit()
        
        logger.info(f"File '{filepath}' removed from database.")
        if apps_updated > 0:
            logger.info(f"Updated {apps_updated} app entries to remove file reference.")
            
    except NoResultFound:
        logger.info(f"File '{filepath}' not present in database.")
    except Exception as e:
        # If there's an error, rollback the session
        db.session.rollback()
        logger.error(f"An error occurred while removing the file path: {str(e)}")

def _library_looks_offline(library_path):
    """Whether a library root looks like it disappeared rather than got emptied on
    purpose. A real unmount usually makes the path stop existing, but a Docker bind
    mount to a host directory commonly keeps the directory itself around - just empty -
    once the host disconnects the drive backing it. Either shape reads the same way
    here: nothing to see, which is indistinguishable from "the drive is gone" without
    this check, and treating it as such is what avoids mass-deleting a whole library's
    tracked files just because the disk was briefly unplugged."""
    if not os.path.isdir(library_path):
        return True
    try:
        return next(os.scandir(library_path), None) is None
    except OSError:
        return True


# If more than this fraction of a library's *currently tracked* files come back
# missing in a single pass, the result is treated as suspicious rather than acted on -
# see remove_missing_files_from_db's own docstring for why.
MISSING_FILES_SANITY_THRESHOLD = 0.5


def remove_missing_files_from_db():
    """Bulk-delete Files rows whose path no longer exists on disk; recompute affected app ownership.

    Skipped per-library when that library's root looks offline (see
    `_library_looks_offline`) - but an unstable network mount (a flaky Samba share, in
    particular) doesn't always fail that cleanly: the root directory can still list a
    handful of entries (a stale cached listing, or one subfolder that happens to still
    be reachable) even while most individual files underneath it are transiently
    unreachable, so `os.path.exists()` on each of them comes back False the same way it
    would for a genuinely deleted file - there is no way to tell "not there" from "could
    not check right now" from that call alone. So this also refuses to act on a library
    where an implausibly large share of its tracked files (see
    MISSING_FILES_SANITY_THRESHOLD) come back missing all at once: a user deleting a
    handful of games is a normal, expected shape for this list, but most of a whole
    library vanishing in one pass looks far more like a mount hiccup than a real mass
    deletion, and the safe move is to leave that library's tracked state untouched and
    let a later, healthier scan sort out what is actually still there. In both cases,
    reconnecting the drive and scanning again picks the files back up unchanged, rather
    than re-processing them as new - nothing here ever needs a file re-verified just
    because it was briefly unreachable.
    """
    all_files = Files.query.all()
    if not all_files:
        return

    by_library = {}
    for f in all_files:
        by_library.setdefault(f.library_id, []).append(f)

    missing = []
    for library_id, files in by_library.items():
        library = db.session.get(Libraries, library_id)
        library_path = library.path if library else None
        if library_path and _library_looks_offline(library_path):
            logger.warning(
                f"Library '{library_path}' looks offline (path missing or empty) - "
                f"skipping removal of its {len(files)} tracked file(s) to avoid losing "
                "their verification/identification state. Reconnect it and scan again, "
                "or remove the library explicitly if it is meant to be empty."
            )
            continue

        library_missing = [f for f in files if not os.path.exists(f.filepath)]
        if library_missing and len(library_missing) / len(files) > MISSING_FILES_SANITY_THRESHOLD:
            logger.warning(
                f"Library '{library_path}' has {len(library_missing)} of its "
                f"{len(files)} tracked file(s) come back missing in this pass - more "
                f"than {int(MISSING_FILES_SANITY_THRESHOLD * 100)}% at once, which "
                "looks like a flaky or partially-reconnected mount rather than genuine "
                "deletions. Skipping removal for this library this pass to avoid losing "
                "their verification/identification state; once the mount is stable "
                "again, a normal scan will clean up anything that's actually gone."
            )
            continue
        missing.extend(library_missing)

    if not missing:
        return
    affected_apps = {a for f in missing for a in f.apps}
    for f in missing:
        db.session.delete(f)
    db.session.flush()
    for app in affected_apps:
        app.owned = len(app.files) > 0
    db.session.commit()
    logger.info(f"Removed {len(missing)} missing files from database.")


def reset_library_tracking():
    """Forget every tracked file and the ownership derived from it - the explicit,
    deliberate escape hatch for exactly the case the safety guards above are
    *supposed* to refuse: a real, intentional mass change (moving to a smaller drive
    a batch at a time, rebuilding the library from scratch, ...) that legitimately
    leaves most or all of a library's tracked files missing at once, which
    remove_missing_files_from_db's own proportional guard would otherwise leave
    untouched rather than risk mistaking for a disconnected drive.

    Unlike that automatic cleanup, this is never triggered by a scan or by anything
    else running on its own - only ever by an admin explicitly asking for it (see the
    resetLibraryTracking mutation), after confirming they understand what it does.
    Every Files row is deleted regardless of whether its path currently exists, and
    every App's `owned` flag is recomputed from what's left (nothing, so all false).
    Everything else - titles, apps, DLC/update catalogue links, settings, users,
    library root configuration - is untouched; the next scan starts completely fresh
    at rediscovering and re-verifying whatever is actually on disk.

    Returns how many file rows were removed.
    """
    count = Files.query.count()
    if not count:
        return 0
    affected_apps = list(Apps.query.filter(Apps.owned.is_(True)).all())
    Files.query.delete(synchronize_session=False)
    db.session.flush()
    for app in affected_apps:
        app.owned = False
    db.session.commit()
    logger.warning(f"Library tracking reset: removed {count} file row(s), admin-requested.")
    return count


def clean_app_record(app_row_id):
    """Forget one specific app row's tracked files (and the row itself) - the
    surgical, single-item version of reset_library_tracking, for recovering one
    stuck or inconsistent entry (e.g. a filename collision suffix like "(2)" that
    outlived the original it was meant to distinguish from) without touching
    anything else. The title itself, and any other app under it (an update or DLC
    left alone), are untouched - only this one row and its files.

    Takes the Apps table's own primary key, not the app_id string: the same
    app_id can legitimately have several rows (one per update version owned), so
    only the row's own id pins down exactly which one to clean. A later scan picks
    the underlying file back up as if it were brand new.

    Returns True if the row was found and cleaned, False if app_row_id doesn't exist.
    """
    app = db.session.get(Apps, app_row_id)
    if app is None:
        return False
    app_id, app_version = app.app_id, app.app_version
    for f in list(app.files):
        db.session.delete(f)
    db.session.flush()
    db.session.delete(app)
    db.session.commit()
    logger.warning(f"Cleaned tracked record for app {app_id} v{app_version} "
                   f"(row {app_row_id}), admin-requested.")
    return True


def clean_title_apps(title_id):
    """Forget every app (base, every update, every DLC) tracked under one title,
    and each one's files - the "yes, everything together" branch of the same
    admin action clean_app_record offers per-item. The title row itself survives,
    same reasoning as clean_app_record: only ownership/file tracking is in scope.

    `title_id` is the 16-hex-digit title id string, uppercase - the same identifier
    every other title-facing part of the API uses (Title.titleId, title(titleId:)),
    not the Titles table's own internal primary key.

    Returns how many app rows were removed. 0 if the title itself isn't tracked.
    """
    title = Titles.query.filter_by(title_id=title_id).first()
    if title is None:
        return 0
    apps = Apps.query.filter_by(title_id=title.id).all()
    if not apps:
        return 0
    count = len(apps)
    for app in apps:
        for f in list(app.files):
            db.session.delete(f)
    db.session.flush()
    for app in apps:
        db.session.delete(app)
    db.session.commit()
    logger.warning(f"Cleaned {count} tracked app record(s) for title {title_id}, admin-requested.")
    return count


def _delete_file_from_disk(f):
    """Best-effort real removal of one Files row's underlying file, for the
    delete_* actions below - a genuine, irreversible deletion, unlike clean_app_record/
    clean_title_apps which only ever touch tracking. Tells the watcher to ignore this
    specific removal first (add_ignored_event), the same way every other deliberate,
    admin/task-driven deletion in this codebase does, so it is never mistaken for an
    externally-deleted file and does not trigger the missing-files safety machinery.
    A file already gone from disk (deleted by hand outside ownfoil, for instance) is
    not an error here - the row still needs to go regardless.

    Returns True if the file is now gone from disk (already was, or just got removed),
    False if it is still there (os.remove failed - permissions, a locked handle, a flaky
    network mount, etc.). Callers MUST check this and must not delete the Files row when
    it's False: doing so used to silently desync the database from disk - the row would
    vanish while the physical file stayed right where it was, so the very next scan would
    pick it back up and report it as a "new" duplicate all over again."""
    if not os.path.exists(f.filepath):
        return True
    add_ignored_event(f.filepath, '')
    try:
        os.remove(f.filepath)
    except OSError as e:
        pop_ignored_event(src_path=f.filepath, dest_path='')
        logger.warning(f"Could not delete {f.filepath} from disk: {e}")
        return False
    return True


def delete_app_record(app_row_id):
    """Delete one specific app row's file(s) from disk *and* forget its tracked
    record - the real, irreversible counterpart to clean_app_record (which only
    ever touches the database). The title itself, and any other app under it, are
    untouched - only this one row and the file(s) it carries.

    Takes the Apps table's own primary key, same reasoning as clean_app_record: an
    app_id can have several rows (one per update version owned), so only the row's
    own id pins down exactly which one to delete.

    Returns True if the row was found and every one of its file(s) was actually removed
    from disk, False if app_row_id doesn't exist OR if any file could not be removed
    (see _delete_file_from_disk). On a partial failure, files that WERE actually removed
    from disk still have their row deleted (their row staying would desync the other
    way - a database row claiming a file exists when it's really gone) - only files that
    are still physically there, and this app's own row, are kept.
    """
    app = db.session.get(Apps, app_row_id)
    if app is None:
        return False
    app_id, app_version = app.app_id, app.app_version
    files = list(app.files)
    removed = [f for f in files if _delete_file_from_disk(f)]
    failed_count = len(files) - len(removed)
    for f in removed:
        db.session.delete(f)
    db.session.flush()
    if failed_count:
        db.session.commit()
        logger.warning(f"App {app_id} v{app_version} (row {app_row_id}): "
                        f"{failed_count}/{len(files)} file(s) could not be removed from "
                        f"disk - keeping its row and those file(s)' row(s).")
        return False
    db.session.delete(app)
    db.session.commit()
    logger.warning(f"Deleted app {app_id} v{app_version} (row {app_row_id}) and "
                   f"{len(files)} file(s) from disk, admin-requested.")
    return True


def delete_title_apps(title_id):
    """Delete every app's file(s) (base, every update, every DLC) tracked under one
    title, from disk, and forget each one's record - the real, irreversible
    counterpart to clean_title_apps. The title row itself survives.

    `title_id` is the 16-hex-digit title id string, same as clean_title_apps.

    Returns how many app rows were FULLY removed (every one of that app's own files was
    actually deleted from disk). 0 if the title itself isn't tracked. An app whose
    file(s) couldn't all be removed from disk keeps its own row and those file(s)' row(s)
    - counted as not removed here - without blocking any of the title's OTHER apps, whose
    files deleted fine, from being removed as usual. A file that WAS actually removed
    from disk still has its row deleted even within an otherwise-kept app (the row
    staying would desync the other way - claiming a file exists when it's really gone).
    """
    title = Titles.query.filter_by(title_id=title_id).first()
    if title is None:
        return 0
    apps = Apps.query.filter_by(title_id=title.id).all()
    if not apps:
        return 0
    removed_app_count = 0
    removed_file_count = 0
    any_failed = False
    for app in apps:
        files = list(app.files)
        removed = [f for f in files if _delete_file_from_disk(f)]
        for f in removed:
            db.session.delete(f)
        removed_file_count += len(removed)
        if len(removed) == len(files):
            db.session.delete(app)
            removed_app_count += 1
        else:
            any_failed = True
    db.session.commit()
    if any_failed:
        logger.warning(f"Title {title_id}: some file(s) could not be removed from disk - "
                        f"their app row(s) were kept.")
    logger.warning(f"Deleted {removed_app_count} app record(s) and {removed_file_count} "
                   f"file(s) from disk for title {title_id}, admin-requested.")
    return removed_app_count


def delete_file_record(file_id):
    """Delete one Files row and its underlying file from disk - the Files admin page's
    per-row delete action. Unlike delete_app_record/delete_title_apps (which target an
    App row and its file(s)), this targets a single Files row directly: the right unit
    for a flat file listing, where a row may carry zero apps (unidentified) or several
    (a multi-content bundle).

    Returns True if the row was found and deleted, False if file_id doesn't exist OR if
    the file could not actually be removed from disk (the row is kept in that case - see
    _delete_file_from_disk - rather than vanishing from the database while the physical
    file stays put, which used to make the very next scan report it as a duplicate again).
    """
    f = db.session.get(Files, file_id)
    if f is None:
        return False
    filepath = f.filepath
    if not _delete_file_from_disk(f):
        logger.warning(f"Not deleting row for '{filepath}' (row {file_id}): file could "
                        f"not be removed from disk.")
        return False
    remove_file_from_apps(f.id)
    db.session.delete(f)
    db.session.commit()
    logger.warning(f"Deleted file '{filepath}' (row {file_id}) from disk, admin-requested.")
    return True


def clean_file_record(file_id):
    """Forget one Files row *without* touching the disk - the Files page's "Clean DB",
    the same action Statistics offers per item (clean_app_record): each app the file
    holds is cleaned the same way, and an unidentified file (no apps) loses only its own
    row. A later scan picks the file back up as if it were new.

    Returns True if the row was found and cleaned, False if file_id doesn't exist.
    """
    f = db.session.get(Files, file_id)
    if f is None:
        return False
    filepath = f.filepath
    app_row_ids = [app.id for app in f.apps]
    for app_row_id in app_row_ids:
        clean_app_record(app_row_id)
    f = db.session.get(Files, file_id)
    if f is not None:
        remove_file_from_apps(f.id)
        db.session.delete(f)
        db.session.commit()
    logger.warning(f"Cleaned tracked record for '{filepath}' (row {file_id}), admin-requested.")
    return True


def increment_download_count(filepath):
    """Increment the download count for a file by filepath"""
    try:
        file_entry = Files.query.filter_by(filepath=filepath).first()
        if file_entry:
            previous = file_entry.download_count
            file_entry.download_count += 1
            db.session.commit()
            logger.debug(f"Download count incremented for '{filepath}': {file_entry.download_count}")
            return True
    except Exception as e:
        db.session.rollback()
        logger.error(f"An error occurred while incrementing download count for '{filepath}': {str(e)}")
        return False

def record_download(filepath, host, user=None, client='other'):
    """Append a DownloadEvent for this file. The history is permanent: nothing is pruned.
    Never raises: the history is a nice-to-have, the download itself must go through."""
    try:
        file_entry = Files.query.filter_by(filepath=filepath).first()
        if file_entry is None:
            return
        first_app = file_entry.apps[0] if file_entry.apps else None
        db.session.add(DownloadEvent(
            file_id=file_entry.id, filename=file_entry.filename, size=file_entry.size,
            title_id=first_app.title.title_id if first_app else None,
            app_type='MULTI' if file_entry.multicontent else (first_app.app_type if first_app else None),
            app_version=first_app.app_version if first_app and not file_entry.multicontent else None,
            user=user, client=client, address=host,
        ))
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Could not record download of '{filepath}': {e}")

@throttle(60, key_func=lambda filepath, host, *args, **kwargs: (filepath, host))
def increment_download_count_throttled(filepath, host, user=None, client='other'):
    """Throttled per (filepath, host) pair: bump the file's counter and log the download."""
    increment_download_count(filepath)
    record_download(filepath, host, user=user, client=client)


def reset_files_organized():
    """Reset the organized flag on all files so the organizer re-evaluates them."""
    Files.query.update({Files.organized: False})
    db.session.commit()
