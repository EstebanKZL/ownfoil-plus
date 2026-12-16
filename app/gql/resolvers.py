"""Query resolvers for the GraphQL API."""
import firmware
import json
import os
from typing import Dict, List, Optional

import strawberry
from .context import sees_admin
from sqlalchemy import text

import media
from constants import APP_TYPE_BASE, APP_TYPE_UPD
from containers.verification import status_of
from db import db, Media
from settings import local_media_enabled
from titledb import store as titledb_store

from .context import GraphQLContext
from .filters import (
    AppFilter, AppType, FileFilter, LibraryHealth, OrderBy, TitleFilter, VerificationStatus,
    APP_FIELDS, APP_FIELDS_EXCEPT_OWNED, APP_ORDER, APP_ORDER_GROUPED,
    FILE_FIELDS, FILE_ORDER, TITLE_FIELDS, TITLE_ORDER,
    build_clauses, order_sql,
)
from .selection import Selection
from .types import (
    App, AppConnection, AppTypeCount, AppVersion, File, FileConnection, Library,
    LibraryStats, Ownership, SizedCountByKey, Task, TaskStatus, Title, TitleConnection,
    TitledbDlc, TitledbVersion, VerificationStatusCount, Worker, decode_json_list,
)


class UnknownTaskName(Exception):
    """Raised for a `taskName` no task registers. Surfaces as a GraphQL error, the
    same way the mutation root reports a write it refused."""


# ------------- column lists -------------

# Map of GraphQL camelCase field name on the Title type → SQL fragment to add
# to the SELECT list. Built dynamically so a query asking for only
# `{titleId, name, bannerUrl}` doesn't drag `description`, `intro`,
# `screenshots`, etc. through SQLite + Python + JSON serialization for every
# title in the page.
_TITLE_COL_MAP = {
    'name':            'td.name AS name',
    'bannerUrl':       'td.banner_url AS banner_url',
    'iconUrl':         'td.icon_url AS icon_url',
    'frontBoxArt':     'td.front_box_art AS front_box_art',
    'description':     'td.description AS description',
    'intro':           'td.intro AS intro',
    'developer':       'td.developer AS developer',
    'publisher':       'td.publisher AS publisher',
    'releaseDate':     'td.release_date AS release_date',
    'category':        'td.category AS category',
    'isDemo':          'td.is_demo AS is_demo',
    'nsuId':           'td.nsu_id AS nsu_id',
    'numberOfPlayers': 'td.number_of_players AS number_of_players',
    'parentId':        'td.parent_id AS parent_id',
    'rank':            'td.rank AS rank',
    'rating':          'td.rating AS rating',
    'ratingContent':   'td.rating_content AS rating_content',
    'region':          'td.region AS region',
    'regions':         'td.regions AS regions',
    'languages':       'td.languages AS languages',
    'language':        'td.language AS language',
    'rightsId':        'td.rights_id AS rights_id',
    'screenshots':     'td.screenshots AS screenshots',
    'size':            'td.size AS size',
    'version':         'td.version AS version',
    'ncaKey':          'td.nca_key AS nca_key',
    'ids':             'td.ids AS ids',
}


def _title_cols(driver: str, sel: "Selection") -> str:
    """Build the title SELECT list, projecting only the columns the client
    actually selected. Drives title_id/source from `ot` for owned-driven
    queries so unrecognized titles (no titledb match) still surface."""
    cols = []
    if driver == "owned":
        cols.append("UPPER(ot.title_id) AS title_id")
        cols.append("COALESCE(td.source, 'unrecognized') AS source")
    else:
        cols.append("UPPER(td.id) AS title_id")
        cols.append("td.source AS source")
    for gql_name, sql_expr in _TITLE_COL_MAP.items():
        if sel.has(gql_name):
            cols.append(sql_expr)
    # `icon(size:)`/`banner(size:)` read the same raw titledb columns as the flat
    # `iconUrl`/`bannerUrl` fields - project them on that request too, guarded so a
    # query asking for both doesn't try to alias the same column twice.
    if sel.has("icon") and not sel.has("iconUrl"):
        cols.append(_TITLE_COL_MAP['iconUrl'])
    if sel.has("banner") and not sel.has("bannerUrl"):
        cols.append(_TITLE_COL_MAP['bannerUrl'])
    if sel.has("ownership"):
        cols.append("ot.id AS ownership_pk")
        cols.append("ot.have_base AS have_base")
        cols.append("ot.up_to_date AS up_to_date")
        cols.append("ot.complete AS complete")
        # The DLC counts a card shows ("DLC 1/2"): only when asked, one lookup each.
        own_sel = sel.child("ownership")
        if own_sel.has("dlcOwned") or own_sel.has("dlcTotal"):
            # A DLC not out yet (its release date still ahead) isn't counted until that
            # day, unless it is already in the library.
            cols.append("(SELECT COUNT(DISTINCT a.app_id) FROM main.apps a "
                        "WHERE a.title_id = ot.id AND a.app_type = 'DLC' "
                        f"AND (a.owned OR NOT ({_DLC_UPCOMING} OR {_dlc_unused_language()}))) AS dlc_total")
            cols.append("(SELECT COUNT(DISTINCT a.app_id) FROM main.apps a "
                        "WHERE a.title_id = ot.id AND a.app_type = 'DLC' AND a.owned) AS dlc_owned")
    return ", ".join(cols)

_FILE_COLS = """
f.id AS id, f.library_id AS library_id, f.filepath AS filepath,
f.folder AS folder, f.filename AS filename, f.extension AS extension,
f.size AS size, f.compressed AS compressed, f.multicontent AS multicontent,
f.nb_content AS nb_content, f.download_count AS download_count,
f.identified AS identified, f.identification_type AS identification_type,
f.identification_error AS identification_error,
f.identification_attempts AS identification_attempts,
f.organized AS organized, f.signature_valid AS signature_valid,
f.hash_valid AS hash_valid, f.hash_modified AS hash_modified,
f.verification_error AS verification_error,
f.verified_at AS verified_at, f.mtime AS mtime, f.added_at AS added_at,
f.keep AS keep
"""

# `titledb.titles` already holds one row per id, merged across the metadata sources by
# titledb.store, so this join needs no dedup predicate. `td.source` is the
# highest-priority source that contributed a field.
_TITLEDB = "titledb.titles"
# A DLC app row whose release date is still ahead: not out yet, so not missing.
_DLC_UPCOMING = "(COALESCE(a.release_date, '') > date('now', 'localtime'))"
# A DLC app row that is a language pack in a language not chosen in Settings
# (dlc_languages.py, registered on each connection by db.py): not missing either.
_DLC_UNUSED_LANGUAGE = "(op_dlc_hidden((SELECT name FROM titledb.titles WHERE id = a.app_id)) = 1)"


def _dlc_unused_language():
    """`_DLC_UNUSED_LANGUAGE`, or plain false while no language is chosen (the default):
    no name lookup per DLC then."""
    import dlc_languages
    return _DLC_UNUSED_LANGUAGE if dlc_languages.chosen_languages() else "0"

# Is the highest known version of this app id owned? Correlated so it reads the same
# whether or not the outer query groups, and NULL-safe: an app with nothing owned is
# behind, not unknown.
_LATEST_VERSION_OWNED = """(
    SELECT IFNULL(MAX(CASE WHEN a2.owned THEN CAST(a2.app_version AS INTEGER) END), -1)
           >= MAX(CAST(a2.app_version AS INTEGER))
    FROM apps a2 WHERE a2.app_id = a.app_id
)"""

# One text box, several ids and names: the app's own metadata (a DLC's name), its
# parent title's name, and either id. TitleFilter/AppFilter AND their fields, so an
# OR across columns has to be its own argument.
_APP_SEARCH = """(
    tda.name LIKE :search COLLATE NOCASE
    OR td.name LIKE :search COLLATE NOCASE
    OR a.app_id LIKE :search COLLATE NOCASE
    OR ot.title_id LIKE :search COLLATE NOCASE
)"""

_TITLE_SEARCH = """(
    td.name LIKE :search COLLATE NOCASE OR td.id LIKE :search COLLATE NOCASE
)"""


# ------------- builders -------------

def _version_int(value) -> int:
    """`apps.app_version` is a text column holding an integer. Mirror SQLite's
    `CAST(x AS INTEGER)`, which yields 0 for anything unparseable, so the value a
    client reads and the value the SQL filters agree.

    `_group_versions` deliberately drops such a row instead: `App.appVersion` is
    non-null and has to say something, while a list of versions is better off not
    inventing one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _iso(value) -> Optional[str]:
    """Datetime columns read through raw text() come back as strings, not
    datetimes - SQLAlchemy only applies type coercion to typed selectables."""
    if value is None:
        return None
    return value.isoformat() if hasattr(value, 'isoformat') else str(value)

def _local_media_urls(title_id: str, icon_url, banner_url, screenshots):
    """Substitute /api/media/... URLs for whatever of icon_url/banner_url/
    screenshots Local artworks (Settings) already has a local copy of, leaving the
    titledb hotlink alone for any slot it doesn't. One query per title it's worth
    calling for at all - skipped entirely when none of the three raw values were
    even selected, and when Local artworks is off, so a plain titledb-only request
    pays nothing extra.

    titles.db itself never learns about this: it stays a pure, freely-rebuildable
    projection of the titledb JSON dump, same as before Local artworks existed. The
    substitution happens once, here, for every reader of these three GraphQL fields
    alike - the web UI and a console's native "Ownfoil" client.

    Also returns the icon/banner `Media` rows themselves (or `None` when there is no
    local copy), plus one `Media` row per screenshot (`None` for entries with no
    local copy), so `_build_title` can hand them to `Title.icon`/`Title.banner`/
    `Title.screenshots` - those fields need a row's filename and stored dimensions to
    answer a `size:` argument other than the CLIENT rendition baked into the three
    url values above."""
    if not (icon_url or banner_url or screenshots) or not local_media_enabled():
        return icon_url, banner_url, screenshots, None, None, None
    rows = Media.query.filter_by(title_id=title_id.upper()).all()
    if not rows:
        return icon_url, banner_url, screenshots, None, None, None
    by_slot = {(r.kind, r.position): r for r in rows}
    # A value already local is the cover chosen in Edit or read from a file: it stays,
    # and the slot's row (the catalogue's copy) doesn't speak for it.
    if media.is_local(icon_url):
        by_slot.pop((media.ICON, 0), None)
    if media.is_local(banner_url):
        by_slot.pop((media.BANNER, 0), None)
    icon_row = by_slot.get((media.ICON, 0))
    banner_row = by_slot.get((media.BANNER, 0))

    def local(kind, position, raw):
        r = by_slot.get((kind, position))
        return media.url_for(title_id, kind, position, media.CLIENT, r.filename) if r else raw

    icon_url = local(media.ICON, 0, icon_url)
    banner_url = local(media.BANNER, 0, banner_url)
    screenshot_rows = None
    if screenshots:
        screenshot_rows = [by_slot.get((media.SCREENSHOT, i)) for i in range(len(screenshots))]
        screenshots = [local(media.SCREENSHOT, i, url) for i, url in enumerate(screenshots)]
    return icon_url, banner_url, screenshots, icon_row, banner_row, screenshot_rows


def _shown_text(text):
    """A store text as shown: left out when written in another script than TitleDB's
    language (a Japanese tagline in the Spanish file - see titledb/language.py)."""
    if not text:
        return text
    from settings import get_settings
    from titledb.language import foreign_text
    return None if foreign_text(text, get_settings()['titles']['language']) else text


def _build_title(row, *, with_apps: bool, with_files: bool) -> Title:
    # `m.get(col)` returns None for columns the resolver didn't project,
    # which lets `_title_cols` skip unselected columns without us crashing
    # on row-attribute access here.
    m = row._mapping
    ownership = None
    if 'ownership_pk' in m and m['ownership_pk'] is not None:
        ownership = Ownership(
            have_base=bool(m.get('have_base')),
            up_to_date=bool(m.get('up_to_date')),
            complete=bool(m.get('complete')),
            dlc_owned=m.get('dlc_owned'),
            dlc_total=m.get('dlc_total'),
        )
    title_id = (m.get('title_id') or "").upper()
    icon_url, banner_url, screenshots, icon_media, banner_media, screenshots_media = _local_media_urls(
        title_id, m.get('icon_url'), m.get('banner_url'), decode_json_list(m.get('screenshots')))
    return Title(
        title_id=strawberry.ID(title_id),
        source=m.get('source') or "titledb",
        name=m.get('name'),
        banner_url=banner_url,
        icon_url=icon_url,
        front_box_art=m.get('front_box_art'),
        description=_shown_text(m.get('description')),
        intro=_shown_text(m.get('intro')),
        developer=m.get('developer'),
        publisher=m.get('publisher'),
        release_date=m.get('release_date'),
        category=decode_json_list(m.get('category')),
        is_demo=m.get('is_demo'),
        nsu_id=m.get('nsu_id'),
        number_of_players=m.get('number_of_players'),
        parent_id=m.get('parent_id'),
        rank=m.get('rank'),
        rating=m.get('rating'),
        rating_content=decode_json_list(m.get('rating_content')),
        region=m.get('region'),
        regions=decode_json_list(m.get('regions')),
        languages=decode_json_list(m.get('languages')),
        language=m.get('language'),
        rights_id=m.get('rights_id'),
        size=m.get('size'),
        version=m.get('version'),
        nca_key=m.get('nca_key'),
        ids=decode_json_list(m.get('ids')),
        ownership=ownership,
        apps_loaded=[] if with_apps else None,
        icon_media=icon_media,
        banner_media=banner_media,
        screenshots_loaded=screenshots,
        screenshots_media=screenshots_media,
    )


def _build_file(row, *, include_filepath: bool) -> File:
    return File(
        id=strawberry.ID(str(row.id)),
        library_id=row.library_id,
        filepath=row.filepath if include_filepath else None,
        folder=row.folder,
        filename=row.filename,
        extension=row.extension,
        size=row.size,
        compressed=bool(row.compressed),
        multicontent=bool(row.multicontent),
        nb_content=row.nb_content or 0,
        download_count=row.download_count or 0,
        identified=bool(row.identified),
        identification_type=row.identification_type,
        identification_error=row.identification_error,
        identification_attempts=row.identification_attempts or 0,
        organized=bool(row.organized),
        signature_valid=None if row.signature_valid is None else bool(row.signature_valid),
        hash_valid=None if row.hash_valid is None else bool(row.hash_valid),
        hash_modified=None if row.hash_modified is None else bool(row.hash_modified),
        verification_error=row.verification_error,
        verified_at=_iso(row.verified_at),
        mtime=row.mtime,
        added_at=_iso(row.added_at),
        keep=bool(getattr(row, 'keep', False)),
    )


# ------------- batch helpers -------------
#
# Each *with_xxx* flag mirrors a sub-selection in the GraphQL query: if the
# client didn't ask for that nested field, we skip the SQL round-trip entirely.

def _load_apps_for_titles(
    title_ids_uc: List[str],
    app_filter: Optional[AppFilter],
    *,
    with_files: bool,
    with_titledb: bool,
    with_versions: bool = False,
    with_latest_owned: bool = False,
    with_files_apps: bool = False,
    titledb_sel: "Selection",
) -> Dict[str, List[App]]:
    """Return apps keyed by uppercase title_id.

    `App.title` is deliberately not hydrated here: the caller already is the title."""
    if not title_ids_uc:
        return {}
    params = {f"t_{i}": tid for i, tid in enumerate(title_ids_uc)}
    placeholders = ",".join(f":t_{i}" for i in range(len(title_ids_uc)))
    extra = build_clauses(app_filter, APP_FIELDS, params)
    extra_sql = (" AND " + " AND ".join(extra)) if extra else ""
    sql = f"""
    SELECT a.id AS id, a.app_id AS app_id, a.app_version AS app_version,
           a.app_type AS app_type, a.owned AS owned,
           a.release_date AS release_date, a.display_version AS display_version,
           ot.title_id AS tuc
    FROM apps a JOIN main.titles ot ON ot.id = a.title_id
    WHERE ot.title_id IN ({placeholders}){extra_sql}
    ORDER BY a.app_id, CAST(a.app_version AS INTEGER), a.id
    """
    rows = db.session.execute(text(sql), params).all()
    out: Dict[str, List[App]] = {tid: [] for tid in title_ids_uc}
    all_apps: List[App] = []
    app_pks = []
    apps_by_pk: Dict[int, App] = {}
    for r in rows:
        a = App(
            id=strawberry.ID(str(r.id)),
            title_id=r.tuc,
            app_id=r.app_id,
            app_version=_version_int(r.app_version),
            app_type=r.app_type,
            owned=bool(r.owned),
            release_date=r.release_date,
            display_version=r.display_version,
            files_loaded=[] if with_files else None,
        )
        out.setdefault(r.tuc, []).append(a)
        all_apps.append(a)
        if with_files:
            apps_by_pk[int(r.id)] = a
            app_pks.append(int(r.id))

    if with_files and app_pks:
        _hydrate_app_files(app_pks, apps_by_pk, with_apps=with_files_apps)
    if with_titledb and all_apps:
        _hydrate_apps_titledb(all_apps, titledb_sel)
    if with_versions and all_apps:
        _hydrate_app_versions(all_apps)
    if with_latest_owned and all_apps:
        _hydrate_app_latest_owned(all_apps)
    return out


def _hydrate_app_files(
    app_pks: List[int], apps_by_pk: Dict[int, App], *, with_apps: bool,
) -> None:
    """Populate .files_loaded on each app in apps_by_pk, including back-link apps."""
    placeholders = ",".join(f":a_{i}" for i in range(len(app_pks)))
    params = {f"a_{i}": pk for i, pk in enumerate(app_pks)}
    sql = f"""
    SELECT af.app_id AS pk, {_FILE_COLS}
    FROM app_files af JOIN files f ON f.id = af.file_id
    WHERE af.app_id IN ({placeholders})
    """
    rows = db.session.execute(text(sql), params).all()
    files_by_pk: Dict[int, File] = {}
    for r in rows:
        app = apps_by_pk.get(int(r.pk))
        if app is None:
            continue
        f = _build_file(r, include_filepath=True)
        f.apps_loaded = [] if with_apps else None
        app.files_loaded.append(f)
        files_by_pk[int(r.id)] = f
    if with_apps and files_by_pk:
        _hydrate_file_apps(list(files_by_pk.keys()), files_by_pk)


def _hydrate_file_apps(
    file_pks: List[int], files_by_pk: Dict[int, "File"], *,
    with_titledb: bool = False,
    titledb_sel: Optional["Selection"] = None,
    with_title: bool = False,
    title_sel: Optional["Selection"] = None,
    with_versions: bool = False,
    with_latest_owned: bool = False,
) -> None:
    """Populate .apps_loaded on each file (m2m back-direction across app_files).

    titledb, title and versions are only hydrated for the top-level `files` query;
    apps reached as the back-link of an app's own files never carry them. `title` is
    what names the game behind an UPDATE file, whose own titledb row usually does not
    exist."""
    placeholders = ",".join(f":f_{i}" for i in range(len(file_pks)))
    params = {f"f_{i}": pk for i, pk in enumerate(file_pks)}
    sql = f"""
    SELECT af.file_id AS pk,
           a.id AS id, a.app_id AS app_id, a.app_version AS app_version,
           a.app_type AS app_type, a.owned AS owned,
           a.release_date AS release_date, a.display_version AS display_version,
           ot.title_id AS title_id
    FROM app_files af JOIN apps a ON a.id = af.app_id
    JOIN main.titles ot ON ot.id = a.title_id
    WHERE af.file_id IN ({placeholders})
    ORDER BY a.id
    """
    rows = db.session.execute(text(sql), params).all()
    backlinked: List[App] = []
    for r in rows:
        f = files_by_pk.get(int(r.pk))
        if f is None:
            continue
        a = App(
            id=strawberry.ID(str(r.id)),
            title_id=r.title_id,
            app_id=r.app_id,
            app_version=_version_int(r.app_version),
            app_type=r.app_type,
            owned=bool(r.owned),
            display_version=r.display_version,
            release_date=r.release_date,
            files_loaded=None,  # don't recursively load files for back-linked apps
        )
        f.apps_loaded.append(a)
        backlinked.append(a)
    if with_titledb and backlinked:
        _hydrate_apps_titledb(backlinked, titledb_sel)
    if with_title and backlinked:
        _hydrate_apps_title(backlinked, title_sel)
    if with_versions and backlinked:
        _hydrate_app_versions(backlinked)
    if with_latest_owned and backlinked:
        _hydrate_app_latest_owned(backlinked)


def _hydrate_apps_titledb(apps: List[App], sel: "Selection") -> None:
    """For each App, attach its own titledb entry keyed by app_id (uppercase).
    Most useful for DLC apps (their titledb row is their own metadata, not the
    parent title's). Single batch SELECT, distinct app_ids only."""
    distinct_ids = list({a.app_id for a in apps if a.app_id})
    if not distinct_ids:
        return
    params = {f"i_{i}": x for i, x in enumerate(distinct_ids)}
    placeholders = ",".join(f":i_{i}" for i in range(len(distinct_ids)))
    sql = f"""
    SELECT {_title_cols('titledb', sel)}
    FROM {_TITLEDB} td
    LEFT JOIN main.titles ot ON ot.title_id = td.id
    WHERE td.id IN ({placeholders})
    """
    rows = db.session.execute(text(sql), params).all()
    by_id: Dict[str, Title] = {}
    for r in rows:
        by_id[(r.title_id or "").upper()] = _build_title(
            r, with_apps=False, with_files=False
        )
    for a in apps:
        a.titledb_loaded = by_id.get(a.app_id)


# titledb stores a title's release date as YYYYMMDD; the versions table already holds
# ISO strings, so the implicit v0 row has to be reshaped to match.
_ISO_RELEASE_DATE = """
CASE WHEN td.release_date IS NOT NULL AND td.release_date != ''
     THEN substr(td.release_date, 1, 4) || '-' || substr(td.release_date, 5, 2)
          || '-' || substr(td.release_date, 7, 2) END
"""


def _hydrate_titledb_versions(titles: List[Title]) -> None:
    """Attach every version titledb knows for each title, catalogue-wide.

    Mirrors `titledb.store.get_all_existing_versions`: the launch build is implicit in
    the title's own release date rather than being a row in `versions`, so it is
    unioned in. `versions.title_id` is normalised to uppercase at import, so this joins
    directly - unlike `cnmts`, which keeps the JSON's lowercase."""
    ids = [t.title_id for t in titles if t.title_id]
    if not ids:
        return
    params = {f"v_{i}": x for i, x in enumerate(ids)}
    placeholders = ",".join(f":v_{i}" for i in range(len(ids)))
    # The firmware each version needs is the cnmt's requiredSystemVersion: the base
    # game's own cnmt for version 0, the update's (title id ending 800) for the rest.
    # cnmts keeps the JSON's lowercase ids. cnmts.json leaves it empty for many older
    # updates: then the value read from the library's own file (apps), when it has it.
    rows = db.session.execute(text(f"""
    SELECT td.id AS key, 0 AS version, {_ISO_RELEASE_DATE} AS release_date,
           COALESCE((SELECT MAX(c.required_system_version) FROM titledb.cnmts c
                     WHERE c.app_id = lower(td.id) AND c.version = 0),
                    (SELECT MAX(a.required_system_version) FROM main.apps a
                     WHERE a.app_id = td.id AND a.app_version = '0')) AS required_system_version
    FROM {_TITLEDB} td
    WHERE td.id IN ({placeholders}) AND td.release_date IS NOT NULL
    UNION ALL
    SELECT v.title_id AS key, v.version AS version, v.release_date AS release_date,
           COALESCE((SELECT MAX(c.required_system_version) FROM titledb.cnmts c
                     WHERE c.app_id = lower(substr(v.title_id, 1, 13) || '800')
                       AND c.version = v.version),
                    (SELECT MAX(a.required_system_version) FROM main.apps a
                     WHERE a.app_id = substr(v.title_id, 1, 13) || '800'
                       AND CAST(a.app_version AS INTEGER) = v.version)) AS required_system_version
    FROM titledb.versions v
    WHERE v.title_id IN ({placeholders})
    ORDER BY key, version
    """), params).all()
    by_id: Dict[str, List[TitledbVersion]] = {}
    for r in rows:
        by_id.setdefault((r.key or "").upper(), []).append(
            TitledbVersion(version=int(r.version), release_date=r.release_date,
                           required_firmware=firmware.format_system_version(r.required_system_version)))
    for t in titles:
        t.available_versions_loaded = by_id.get(t.title_id, [])


def _hydrate_titledb_dlc(titles: List[Title], sel: "Selection") -> None:
    """Attach every DLC titledb attributes to each title.

    `cnmts.app_id` and `other_application_id` are stored as the JSON had them -
    lowercase - while `titledb.titles.id` is uppercase, so both sides need normalising
    here. title_type 130 is the DLC marker."""
    ids = [t.title_id for t in titles if t.title_id]
    if not ids:
        return
    params = {f"d_{i}": x.lower() for i, x in enumerate(ids)}
    placeholders = ",".join(f":d_{i}" for i in range(len(ids)))
    titledb_sel = sel.child("titledb")
    rows = db.session.execute(text(f"""
    SELECT UPPER(c.other_application_id) AS key, UPPER(c.app_id) AS dlc_app_id,
           MAX(c.version) AS version, {_title_cols('titledb', titledb_sel)}
    FROM titledb.cnmts c
    LEFT JOIN {_TITLEDB} td ON td.id = UPPER(c.app_id)
    LEFT JOIN main.titles ot ON ot.title_id = UPPER(c.app_id)
    WHERE LOWER(c.other_application_id) IN ({placeholders}) AND c.title_type = 130
    GROUP BY c.app_id
    ORDER BY key, dlc_app_id
    """), params).all()
    want_titledb = sel.has("titledb")
    by_id: Dict[str, List[TitledbDlc]] = {}
    for r in rows:
        by_id.setdefault((r.key or "").upper(), []).append(TitledbDlc(
            app_id=r.dlc_app_id,
            version=int(r.version) if r.version is not None else None,
            titledb=_build_title(r, with_apps=False, with_files=False)
                    if want_titledb and r._mapping.get('title_id') else None,
            **_dlc_language(r),
        ))
    # Then the DLC only the catalogue lists (cnmts.json has just the dumped ones, so
    # Biomutant's language packs are only here): every id in each game's DLC range,
    # at version 0 - titledb.store.get_all_dlc_versions does the same for the library.
    spans = [(t.title_id, titledb_store.dlc_id_range(t.title_id)) for t in titles if t.title_id]
    spans = [(game, span) for game, span in spans if span]
    if spans:
        span_params = {}
        for i, (_game, (low, high)) in enumerate(spans):
            span_params[f"lo_{i}"], span_params[f"hi_{i}"] = low, high
        where = " OR ".join(f"(td.id BETWEEN :lo_{i} AND :hi_{i})" for i in range(len(spans)))
        listed = db.session.execute(text(f"""
        SELECT UPPER(td.id) AS dlc_app_id, {_title_cols('titledb', titledb_sel)}
        FROM {_TITLEDB} td
        LEFT JOIN main.titles ot ON ot.title_id = UPPER(td.id)
        WHERE {where}
        ORDER BY dlc_app_id
        """), span_params).all()
        for r in listed:
            game = f"{(int(r.dlc_app_id, 16) - 0x1000) & ~0xFFF:016X}"
            known = by_id.setdefault(game, [])
            if any(d.app_id == r.dlc_app_id for d in known):
                continue
            known.append(TitledbDlc(
                app_id=r.dlc_app_id, version=0,
                titledb=_build_title(r, with_apps=False, with_files=False)
                        if want_titledb and r._mapping.get('title_id') else None,
                **_dlc_language(r)))
        for known in by_id.values():
            known.sort(key=lambda d: d.app_id)
    for t in titles:
        t.available_dlc_loaded = by_id.get(t.title_id, [])


def _dlc_language(row) -> dict:
    """A catalogue DLC row's language-pack facts (TitledbDlc.language / unusedLanguage),
    from its name when the query selected it."""
    import dlc_languages
    name = row._mapping.get('name')
    language = dlc_languages.pack_language(name)
    chosen = dlc_languages.chosen_languages()
    return {'language': language,
            'unused_language': bool(language and chosen and language not in chosen)}


def _hydrate_apps_title(apps: List[App], sel: "Selection") -> None:
    """Attach each app's parent title, so a card can show the title's name and
    ownership without a second round trip. Driven from main.titles, so a title with
    no titledb match still comes back (with null metadata)."""
    distinct_ids = list({a.title_id for a in apps if a.title_id})
    if not distinct_ids:
        return
    params = {f"p_{i}": x for i, x in enumerate(distinct_ids)}
    placeholders = ",".join(f":p_{i}" for i in range(len(distinct_ids)))
    sql = f"""
    SELECT {_title_cols('owned', sel)}
    FROM main.titles ot
    LEFT JOIN {_TITLEDB} td ON td.id = ot.title_id
    WHERE ot.title_id IN ({placeholders})
    """
    rows = db.session.execute(text(sql), params).all()
    by_id = {(r.title_id or "").upper(): _build_title(r, with_apps=False, with_files=False)
             for r in rows}
    for a in apps:
        a.title = by_id.get((a.title_id or "").upper())


def _hydrate_app_versions(apps: List[App]) -> None:
    """Attach the version history behind each app.

    A Switch update ships as its own app id, so the versions of a BASE app are its
    title's UPDATE apps; for every other app they are the rows sharing its app id.
    Two batched queries, one per keying."""
    base_apps = [a for a in apps if a.app_type == APP_TYPE_BASE]
    other_apps = [a for a in apps if a.app_type != APP_TYPE_BASE]

    if base_apps:
        title_ids = list({a.title_id for a in base_apps if a.title_id})
        params = {f"v_{i}": x for i, x in enumerate(title_ids)}
        placeholders = ",".join(f":v_{i}" for i in range(len(title_ids)))
        sql = f"""
        SELECT ot.title_id AS key, a.app_version AS app_version,
               a.owned AS owned, a.release_date AS release_date,
               a.display_version AS display_version
        FROM apps a JOIN main.titles ot ON ot.id = a.title_id
        WHERE ot.title_id IN ({placeholders}) AND a.app_type = :upd
        ORDER BY CAST(a.app_version AS INTEGER)
        """
        by_title = _group_versions(sql, dict(params, upd=APP_TYPE_UPD))
        for a in base_apps:
            a.versions = by_title.get(a.title_id, [])

    if other_apps:
        app_ids = list({a.app_id for a in other_apps if a.app_id})
        params = {f"v_{i}": x for i, x in enumerate(app_ids)}
        placeholders = ",".join(f":v_{i}" for i in range(len(app_ids)))
        sql = f"""
        SELECT a.app_id AS key, a.app_version AS app_version,
               a.owned AS owned, a.release_date AS release_date,
               a.display_version AS display_version
        FROM apps a
        WHERE a.app_id IN ({placeholders})
        ORDER BY CAST(a.app_version AS INTEGER)
        """
        by_app = _group_versions(sql, params)
        for a in other_apps:
            a.versions = by_app.get(a.app_id, [])


def _hydrate_app_latest_owned(apps: List[App]) -> None:
    """Attach the newest owned version behind each app, keyed exactly as
    `_hydrate_app_versions` keys `versions` - a BASE app's "latest owned" is the
    highest owned UPDATE of its title, not a version of its own BASE row (which is
    always version 0)."""
    base_apps = [a for a in apps if a.app_type == APP_TYPE_BASE]
    other_apps = [a for a in apps if a.app_type != APP_TYPE_BASE]
    # The only aggregate, so SQLite reads the bare columns from the MAX row - same
    # trick resolve_apps' own grouped page query relies on.
    cols = ("MAX(CAST(a.app_version AS INTEGER)) AS app_version, a.owned AS owned, "
            "a.release_date AS release_date, a.display_version AS display_version")

    if base_apps:
        title_ids = list({a.title_id for a in base_apps if a.title_id})
        params = {f"l_{i}": x for i, x in enumerate(title_ids)}
        placeholders = ",".join(f":l_{i}" for i in range(len(title_ids)))
        sql = f"""
        SELECT ot.title_id AS key, {cols}
        FROM apps a JOIN main.titles ot ON ot.id = a.title_id
        WHERE ot.title_id IN ({placeholders}) AND a.app_type = :upd AND a.owned
        GROUP BY ot.title_id
        """
        by_title = _group_versions(sql, dict(params, upd=APP_TYPE_UPD))
        for a in base_apps:
            a.latest_owned_version = next(iter(by_title.get(a.title_id, [])), None)

    if other_apps:
        app_ids = list({a.app_id for a in other_apps if a.app_id})
        params = {f"l_{i}": x for i, x in enumerate(app_ids)}
        placeholders = ",".join(f":l_{i}" for i in range(len(app_ids)))
        sql = f"""
        SELECT a.app_id AS key, {cols}
        FROM apps a
        WHERE a.app_id IN ({placeholders}) AND a.owned
        GROUP BY a.app_id
        """
        by_app = _group_versions(sql, params)
        for a in other_apps:
            a.latest_owned_version = next(iter(by_app.get(a.app_id, [])), None)


def _group_versions(sql: str, params: dict) -> Dict[str, List[AppVersion]]:
    out: Dict[str, List[AppVersion]] = {}
    for r in db.session.execute(text(sql), params).all():
        try:
            version = int(r.app_version)
        except (TypeError, ValueError):
            continue
        out.setdefault(r.key, []).append(
            AppVersion(version=version, owned=bool(r.owned), release_date=r.release_date,
                       display_version=r.display_version))
    return out


# ------------- top-level resolvers -------------

def resolve_title(title_id: str, ctx: GraphQLContext, info) -> Optional[Title]:
    if not ctx.can_shop:
        return None
    tid = title_id.upper()

    sel = Selection.from_info(info)
    apps_sel = sel.child("apps")
    files_sel = apps_sel.child("files")
    apps_titledb_sel = apps_sel.child("titledb")
    want_apps = ctx.can_shop and sel.has("apps")
    want_apps_files = sees_admin(ctx) and want_apps and apps_sel.has("files")
    # downloadableFile/downloadUrl/downloadSize/downloadExtension are shop-visible
    # (not admin-only like files itself), but all four project out of the exact same
    # underlying fetch - a shop client reading this title's `apps` for its own detail
    # page (Tinfoil/Sphaira both do, see TITLE_QUERY's base/updates/dlc aliases) needs
    # that fetch to run too, just without exposing the full File objects it fills in.
    # See File.files()'s own extra admin check for why that's still safe even when
    # both kinds are requested together. Mirrors resolve_apps' own want_downloadable.
    want_apps_downloadable = want_apps and (
        apps_sel.has("downloadableFile") or apps_sel.has("downloadUrl") or
        apps_sel.has("downloadSize") or apps_sel.has("downloadExtension"))
    hydrate_apps_files = want_apps_files or want_apps_downloadable
    want_apps_titledb = want_apps and apps_sel.has("titledb")
    want_apps_versions = want_apps and apps_sel.has("versions")
    want_apps_latest = want_apps and apps_sel.has("latestOwnedVersion")
    want_apps_files_apps = want_apps_files and files_sel.has("apps")
    want_available_versions = sel.has("availableVersions") or sel.has("requiredFirmware")
    want_available_dlc = sel.has("availableDlc")

    # Drive from main.titles when this title is owned (so unrecognized titles surface),
    # otherwise drive from titledb. Both stores keep title_id in uppercase.
    sql = f"""
    SELECT {_title_cols('owned', sel)}
    FROM main.titles ot
    LEFT JOIN {_TITLEDB} td ON td.id = ot.title_id
    WHERE ot.title_id = :tid
    UNION ALL
    SELECT {_title_cols('titledb', sel)}
    FROM {_TITLEDB} td
    LEFT JOIN main.titles ot ON ot.title_id = td.id
    WHERE td.id = :tid AND ot.id IS NULL
    LIMIT 1
    """
    row = db.session.execute(text(sql), {"tid": tid}).first()
    if not row:
        return None
    title = _build_title(row, with_apps=want_apps, with_files=hydrate_apps_files)
    if want_apps:
        apps_map = _load_apps_for_titles(
            [tid], None,
            with_files=hydrate_apps_files,
            with_titledb=want_apps_titledb,
            with_versions=want_apps_versions,
            with_latest_owned=want_apps_latest,
            with_files_apps=want_apps_files_apps,
            titledb_sel=apps_titledb_sel,
        )
        title.apps_loaded = apps_map.get(tid, [])
    if want_available_versions:
        _hydrate_titledb_versions([title])
    if want_available_dlc:
        _hydrate_titledb_dlc([title], sel.child("availableDlc"))
    return title


# Whether an owned title (aliased `ot` by resolve_titles) has, among every app -
# base, update, DLC alike - currently attached to it, at least one file with the given
# verification verdict. Reused for both the Corrupt and Repack buckets below, each
# with its own column condition.
_TITLE_HAS_FILE_WHERE = """
EXISTS (
    SELECT 1 FROM apps ap
    JOIN app_files af ON af.app_id = ap.id
    JOIN files fl ON fl.id = af.file_id
    WHERE ap.title_id = ot.id AND {condition}
)
"""
_CORRUPT_CONDITION = "fl.hash_valid = 0 AND (fl.hash_modified IS NULL OR fl.hash_modified = 0)"
_REPACK_CONDITION = "fl.signature_valid = 0 AND fl.hash_valid = 1"


def _library_health_clause(health: LibraryHealth) -> str:
    """The WHERE fragment for one LibraryHealth bucket - see the enum's own
    description for the exact priority order this encodes (Corrupt first, then
    Repack, then Complete, Incomplete as the catch-all)."""
    is_corrupt = _TITLE_HAS_FILE_WHERE.format(condition=_CORRUPT_CONDITION)
    is_repack = _TITLE_HAS_FILE_WHERE.format(condition=_REPACK_CONDITION)
    is_complete = "COALESCE(ot.up_to_date, 0) = 1 AND COALESCE(ot.complete, 0) = 1"

    if health == LibraryHealth.CORRUPT:
        return is_corrupt
    if health == LibraryHealth.REPACK:
        return f"NOT ({is_corrupt}) AND ({is_repack})"
    if health == LibraryHealth.COMPLETE:
        return f"NOT ({is_corrupt}) AND NOT ({is_repack}) AND {is_complete}"
    return f"NOT ({is_corrupt}) AND NOT ({is_repack}) AND NOT ({is_complete})"  # INCOMPLETE


def _favorite_clause(ctx, favorite, column, where, params):
    """The signed-in caller's favourites (or everything else): `favorite: true` matches
    nothing for an anonymous caller, who has none."""
    user = getattr(ctx, 'user', None)
    user_id = getattr(user, 'id', None)
    if user_id is None:
        if favorite:
            where.append("0")
        return
    params["fav_user"] = int(user_id)
    where.append(f"{'' if favorite else 'NOT '}EXISTS (SELECT 1 FROM main.favorite fv "
                 f"WHERE fv.user_id = :fav_user AND fv.title_id = {column})")


def resolve_titles(*, owned: Optional[bool], filter: Optional[TitleFilter],
                    search: Optional[str] = None, order_by: Optional[OrderBy] = None,
                    library_health: Optional[LibraryHealth] = None,
                    missing_app_type: Optional[AppType] = None,
                    library_path: Optional[str] = None,
                    page: int, page_size: int, ctx: GraphQLContext, info,
                    favorite: Optional[bool] = None, console: Optional[str] = None,
                    library_id: Optional[int] = None,
                    publisher: Optional[str] = None,
                    publishers: Optional[List[str]] = None,
                    library_ids: Optional[List[int]] = None,
                    file_checks: Optional[List[str]] = None) -> TitleConnection:
    if not ctx.can_shop:
        return TitleConnection(total=0, items=[])
    page = max(1, page)
    page_size = max(1, min(page_size, 500))

    sel = Selection.from_info(info)
    items_sel = sel.child("items")
    apps_sel = items_sel.child("apps")
    files_sel = apps_sel.child("files")
    apps_titledb_sel = apps_sel.child("titledb")
    want_items = sel.has("items")
    want_apps = want_items and items_sel.has("apps")
    want_apps_files = sees_admin(ctx) and want_apps and apps_sel.has("files")
    # Same four-field check as resolve_apps' want_downloadable and resolve_title's
    # want_apps_downloadable - downloadUrl/downloadSize/downloadExtension project out
    # of the same underlying fetch as downloadableFile, so any of the four needs it.
    want_apps_downloadable = want_apps and (
        apps_sel.has("downloadableFile") or apps_sel.has("downloadUrl") or
        apps_sel.has("downloadSize") or apps_sel.has("downloadExtension"))
    hydrate_apps_files = want_apps_files or want_apps_downloadable
    want_apps_titledb = want_apps and apps_sel.has("titledb")
    want_apps_versions = want_apps and apps_sel.has("versions")
    want_apps_latest = want_apps and apps_sel.has("latestOwnedVersion")
    want_apps_files_apps = want_apps_files and files_sel.has("apps")
    want_available_versions = want_items and (
        items_sel.has("availableVersions") or items_sel.has("requiredFirmware"))
    want_available_dlc = want_items and items_sel.has("availableDlc")
    want_total = sel.has("total")

    params: dict = {}
    where = build_clauses(filter, TITLE_FIELDS, params)

    if owned is True:
        # Driver = main.titles, LEFT JOIN titledb. Unrecognized titles surface
        # with null titledb fields rather than being dropped.
        from_sql = (
            f"FROM main.titles ot "
            f"LEFT JOIN {_TITLEDB} td ON td.id = ot.title_id"
        )
        default_order = "ot.title_id"
        cols = _title_cols("owned", items_sel)
    elif owned is False:
        from_sql = (
            f"FROM {_TITLEDB} td "
            f"LEFT JOIN main.titles ot ON ot.title_id = td.id"
        )
        where.append("ot.id IS NULL")
        default_order = "td.id"
        cols = _title_cols("titledb", items_sel)
    else:
        from_sql = (
            f"FROM {_TITLEDB} td "
            f"LEFT JOIN main.titles ot ON ot.title_id = td.id"
        )
        default_order = "td.id"
        cols = _title_cols("titledb", items_sel)

    if search:
        params["search"] = f"%{search}%"
        where.append(_TITLE_SEARCH)
    if library_health is not None:
        # Only meaningful for owned titles - a catalogue-only row has no apps/files to
        # inspect at all, so it can never be Complete/Incomplete/Corrupt/Repack.
        if owned is not True:
            where.append("0")  # matches nothing, rather than silently ignoring the arg
        else:
            where.append(_library_health_clause(library_health))
    if missing_app_type is not None:
        # For the Stats page's "registered vs owned" app-type breakdown: which titles
        # have an app of this type tracked at all (so it's counted in "registered")
        # but don't actually own it - e.g. a title where an update or DLC was scanned
        # but the base game's own file never was. Same "only meaningful when owned"
        # reasoning as library_health above.
        if owned is not True:
            where.append("0")
        else:
            where.append(
                "EXISTS (SELECT 1 FROM apps ap WHERE ap.title_id = ot.id "
                "AND ap.app_type = :missing_app_type AND ap.owned = 0)")
            params["missing_app_type"] = missing_app_type.value
    if library_path is not None:
        # For Stats' per-library detail view: which titles have at least one owned
        # file physically under this specific library root. Same "only meaningful
        # when owned" reasoning as the other two title-scoping args above.
        if owned is not True:
            where.append("0")
        else:
            where.append(
                "EXISTS (SELECT 1 FROM apps ap "
                "JOIN app_files af ON af.app_id = ap.id "
                "JOIN files fl ON fl.id = af.file_id "
                "JOIN libraries lib ON lib.id = fl.library_id "
                "WHERE ap.title_id = ot.id AND lib.path = :library_path)")
            params["library_path"] = library_path
    if favorite is not None:
        _favorite_clause(ctx, favorite, "COALESCE(ot.title_id, td.id)", where, params)
    # Nintendo Switch 2 titles have ids starting with 04.
    if console == 'switch2':
        where.append("COALESCE(ot.title_id, td.id) LIKE '04%'")
    elif console == 'switch':
        where.append("COALESCE(ot.title_id, td.id) NOT LIKE '04%'")
    _folder_and_check_clauses(ctx, "ot.id", library_id, library_ids, file_checks, where, params)
    names = [p for p in ([publisher] if publisher else []) + list(publishers or []) if p][:200]
    if names:
        # One publisher or several (the Library's filter): any of them.
        marks = ",".join(f":pub_{i}" for i in range(len(names)))
        where.append(f"td.publisher IN ({marks})")
        params.update({f"pub_{i}": name for i, name in enumerate(names)})
    order_by_sql = order_sql(order_by, TITLE_ORDER, default_order)

    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    total = 0
    if want_total:
        count_sql = f"SELECT COUNT(*) {from_sql}{where_sql}"
        total = db.session.execute(text(count_sql), params).scalar() or 0

    if not want_items:
        return TitleConnection(total=int(total), items=[])

    page_sql = f"""
    SELECT {cols}
    {from_sql}
    {where_sql}
    ORDER BY {order_by_sql}
    LIMIT :limit OFFSET :offset
    """
    page_params = dict(params, limit=page_size, offset=(page - 1) * page_size)
    rows = db.session.execute(text(page_sql), page_params).all()

    titles = [_build_title(r, with_apps=want_apps, with_files=hydrate_apps_files)
              for r in rows]
    title_ids_uc = [(r.title_id or "").upper() for r in rows]

    if want_apps and title_ids_uc:
        apps_map = _load_apps_for_titles(
            title_ids_uc, None,
            with_files=hydrate_apps_files,
            with_titledb=want_apps_titledb,
            with_versions=want_apps_versions,
            with_latest_owned=want_apps_latest,
            with_files_apps=want_apps_files_apps,
            titledb_sel=apps_titledb_sel,
        )
        for t, tid in zip(titles, title_ids_uc):
            t.apps_loaded = apps_map.get(tid, [])

    if want_available_versions and titles:
        _hydrate_titledb_versions(titles)
    if want_available_dlc and titles:
        _hydrate_titledb_dlc(titles, items_sel.child("availableDlc"))

    return TitleConnection(total=int(total), items=titles)


def resolve_apps(*, owned: Optional[bool], app_type: Optional[List[AppType]],
                  filter: Optional[AppFilter],
                  up_to_date: Optional[bool] = None, complete: Optional[bool] = None,
                  search: Optional[str] = None, order_by: Optional[OrderBy] = None,
                  group_by_app_id: bool = False,
                  page: int, page_size: int, ctx: GraphQLContext, info,
                  only_pk: Optional[str] = None, console: Optional[str] = None, library_id: Optional[int] = None,
                  favorite: Optional[bool] = None,
                  publisher: Optional[str] = None,
                  publishers: Optional[List[str]] = None,
                  library_ids: Optional[List[int]] = None,
                  file_checks: Optional[List[str]] = None) -> AppConnection:
    if not ctx.can_shop:
        return AppConnection(total=0, items=[])
    page = max(1, page)
    page_size = max(1, min(page_size, 1000))

    # Reached as `app(id:)` the selection set is the item's own fields, not a
    # connection's `{total, items}`, so the nested gates hang off it directly.
    sel = Selection.from_info(info)
    items_sel = sel if only_pk is not None else sel.child("items")
    want_items = True if only_pk is not None else sel.has("items")
    want_total = False if only_pk is not None else sel.has("total")

    files_sel = items_sel.child("files")
    titledb_sel = items_sel.child("titledb")
    title_sel = items_sel.child("title")
    want_files = sees_admin(ctx) and want_items and items_sel.has("files")
    # downloadableFile/downloadUrl/downloadSize/downloadExtension are shop-visible
    # (not admin-only like files itself), but all four project out of the exact same
    # underlying fetch - a shop client reading this top-level `apps` query for its
    # catalogue (Tinfoil/Sphaira both do) needs that fetch to run too, just without
    # exposing the full File objects it fills in. See File.files()'s own extra admin
    # check for why that's still safe even when both kinds are requested together.
    want_downloadable = want_items and (
        items_sel.has("downloadableFile") or items_sel.has("downloadUrl") or
        items_sel.has("downloadSize") or items_sel.has("downloadExtension"))
    hydrate_files = want_files or want_downloadable
    want_titledb = want_items and items_sel.has("titledb")
    want_title = want_items and items_sel.has("title")
    want_versions = want_items and items_sel.has("versions")
    want_latest_owned = want_items and items_sel.has("latestOwnedVersion")
    want_files_apps = hydrate_files and files_sel.has("apps")

    params: dict = {}
    where = build_clauses(filter, APP_FIELDS_EXCEPT_OWNED, params)
    if only_pk is not None:
        params["only_pk"] = only_pk
        where.append("a.id = :only_pk")
    having: List[str] = []
    # Both spellings of ownership land here - the `owned:` shorthand and
    # `filter: {owned:}` - so they cannot disagree. Grouped, owned is a property of the
    # app id as a whole (any version of it), which is a HAVING on the group rather than
    # a WHERE on one row; ungrouped the two are the same clause anyway. Given both, they
    # AND, so asking for owned and unowned at once correctly matches nothing.
    # SUM rather than MAX for the same reason the page query uses it: the page's
    # bare-column resolution depends on there being exactly one min/max aggregate.
    owned_col = "(SUM(a.owned) > 0)" if group_by_app_id else "a.owned"
    owned_args = [v for v in (owned, filter.owned if filter else None) if v is not None]
    for i, value in enumerate(owned_args):
        params[f"owned_{i}"] = 1 if value else 0
        (having if group_by_app_id else where).append(f"{owned_col} = :owned_{i}")
    if app_type:
        params.update({f"at_{i}": t.value for i, t in enumerate(app_type)})
        where.append(f"a.app_type IN ({','.join(f':at_{i}' for i in range(len(app_type)))})")
    if up_to_date is not None:
        params["utd_arg"] = 1 if up_to_date else 0
        where.append(f"""(CASE WHEN a.app_type = '{APP_TYPE_BASE}' THEN ot.up_to_date
                          ELSE {_LATEST_VERSION_OWNED} END) = :utd_arg""")
    if complete is not None:
        # Only a title knows whether its DLC set is complete, so this never matches a
        # DLC or UPDATE app - the same rows the UI's completion filter drops today.
        params["cpl_arg"] = 1 if complete else 0
        where.append(f"a.app_type = '{APP_TYPE_BASE}' AND ot.complete = :cpl_arg")
    if search:
        params["search"] = f"%{search}%"
        where.append(_APP_SEARCH)
    if favorite is not None:
        _favorite_clause(ctx, favorite, "ot.title_id", where, params)
    # Nintendo Switch 2 titles have ids starting with 04 (their DLC and updates too).
    if console == 'switch2':
        where.append("a.app_id LIKE '04%'")
    elif console == 'switch':
        where.append("a.app_id NOT LIKE '04%'")
    _folder_and_check_clauses(ctx, "a.title_id", library_id, library_ids, file_checks, where, params)
    names = [p for p in ([publisher] if publisher else []) + list(publishers or []) if p][:200]
    if names:
        # One publisher or several (the Library's filter): any of them.
        marks = ",".join(f":pub_{i}" for i in range(len(names)))
        where.append(f"td.publisher IN ({marks})")
        params.update({f"pub_{i}": name for i, name in enumerate(names)})

    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    group_sql = " GROUP BY a.app_id" if group_by_app_id else ""
    having_sql = (" HAVING " + " AND ".join(having)) if having else ""
    from_sql = f"""
    FROM apps a
    JOIN main.titles ot ON ot.id = a.title_id
    LEFT JOIN {_TITLEDB} td ON td.id = ot.title_id
    LEFT JOIN {_TITLEDB} tda ON tda.id = a.app_id
    """

    total = 0
    if want_total:
        counted = "COUNT(*)" if not group_by_app_id else "COUNT(DISTINCT a.app_id)"
        if having:
            # A HAVING on the group can only be counted by counting the groups back.
            count_sql = (f"SELECT COUNT(*) FROM (SELECT a.app_id {from_sql}"
                         f"{where_sql}{group_sql}{having_sql})")
        else:
            count_sql = f"SELECT {counted} {from_sql}{where_sql}"
        total = db.session.execute(text(count_sql), params).scalar() or 0

    if not want_items:
        return AppConnection(total=int(total), items=[])

    # Grouped, the item stands for every version of the app id - and it is one of them,
    # not a composite. `MAX(CAST(...))` is the query's only min/max aggregate, which is
    # what makes SQLite resolve every bare column (a.id, a.release_date, a.app_type)
    # from that same highest-version row: the item is a real app that `app(id:)` returns
    # unchanged. Ownership is the one deliberately group-level field - owned if any
    # version is - so it uses SUM rather than MAX, which would make the bare-column rule
    # ambiguous and silently reintroduce the composite.
    order_by_sql = order_sql(order_by, APP_ORDER_GROUPED if group_by_app_id else APP_ORDER,
                             "a.app_id" if group_by_app_id else "a.id")
    page_sql = f"""
    SELECT a.id AS id, a.app_id AS app_id,
           MAX(CAST(a.app_version AS INTEGER)) AS app_version,
           a.app_type AS app_type, (SUM(a.owned) > 0) AS owned,
           a.release_date AS release_date, a.display_version AS display_version,
           ot.title_id AS title_id
    {from_sql}
    {where_sql}{group_sql}{having_sql}
    ORDER BY {order_by_sql}
    LIMIT :limit OFFSET :offset
    """ if group_by_app_id else f"""
    SELECT a.id AS id, a.app_id AS app_id, a.app_version AS app_version,
           a.app_type AS app_type, a.owned AS owned,
           a.release_date AS release_date, a.display_version AS display_version,
           ot.title_id AS title_id
    {from_sql}
    {where_sql}
    ORDER BY {order_by_sql}
    LIMIT :limit OFFSET :offset
    """
    page_params = dict(params, limit=page_size, offset=(page - 1) * page_size)
    rows = db.session.execute(text(page_sql), page_params).all()

    apps_by_pk: Dict[int, App] = {}
    items: List[App] = []
    for r in rows:
        a = App(
            id=strawberry.ID(str(r.id)),
            title_id=r.title_id,
            app_id=r.app_id,
            app_version=_version_int(r.app_version),
            app_type=r.app_type,
            owned=bool(r.owned),
            release_date=r.release_date,
            display_version=r.display_version,
            files_loaded=[] if hydrate_files else None,
        )
        items.append(a)
        if hydrate_files:
            apps_by_pk[int(r.id)] = a

    if hydrate_files and apps_by_pk:
        _hydrate_app_files(list(apps_by_pk.keys()), apps_by_pk, with_apps=want_files_apps)
    if want_titledb and items:
        _hydrate_apps_titledb(items, titledb_sel)
    if want_title and items:
        _hydrate_apps_title(items, title_sel)
    if want_versions and items:
        _hydrate_app_versions(items)
    if want_latest_owned and items:
        _hydrate_app_latest_owned(items)

    return AppConnection(total=int(total), items=items)


def resolve_files(*, filter: Optional[FileFilter], page: int, page_size: int,
                   ctx: GraphQLContext, info, order_by: Optional[OrderBy] = None,
                   only_pk: Optional[str] = None) -> FileConnection:
    if not sees_admin(ctx):
        return FileConnection(total=0, items=[])
    page = max(1, page)
    page_size = max(1, min(page_size, 1000))

    # As in resolve_apps: `file(id:)` selects the item's fields directly.
    sel = Selection.from_info(info)
    items_sel = sel if only_pk is not None else sel.child("items")
    want_items = True if only_pk is not None else sel.has("items")
    want_total = False if only_pk is not None else sel.has("total")

    apps_sel = items_sel.child("apps")
    apps_titledb_sel = apps_sel.child("titledb")
    apps_title_sel = apps_sel.child("title")
    want_apps = want_items and items_sel.has("apps")
    want_apps_titledb = want_apps and apps_sel.has("titledb")
    want_apps_title = want_apps and apps_sel.has("title")
    want_apps_versions = want_apps and apps_sel.has("versions")
    want_apps_latest = want_apps and apps_sel.has("latestOwnedVersion")
    want_library = want_items and items_sel.has("library")

    params: dict = {}
    where = build_clauses(filter, FILE_FIELDS, params)
    # Not a plain column, so it's not in FILE_FIELDS/build_clauses - matches ANY of
    # the given values (an app type this file carries via app_files, or MULTI for
    # "carries more than one app"), same OR semantics as the Files admin page's own
    # "Content" filter chip, which this exists to back server-side.
    if filter and filter.content:
        values = {c.value for c in filter.content}
        ors = []
        types = [v for v in values if v != 'multi']
        if types:
            params.update({f"ct_{i}": t for i, t in enumerate(types)})
            in_list = ", ".join(f":ct_{i}" for i in range(len(types)))
            ors.append(f"""EXISTS (
                SELECT 1 FROM app_files af JOIN apps a2 ON a2.id = af.app_id
                WHERE af.file_id = f.id AND a2.app_type IN ({in_list})
            )""")
        if 'multi' in values:
            ors.append("f.multicontent = 1")
        if ors:
            where.append("(" + " OR ".join(ors) + ")")
    if only_pk is not None:
        params["only_pk"] = only_pk
        where.append("f.id = :only_pk")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    total = 0
    if want_total:
        count_sql = f"SELECT COUNT(*) FROM files f{where_sql}"
        total = db.session.execute(text(count_sql), params).scalar() or 0

    if not want_items:
        return FileConnection(total=int(total), items=[])

    page_sql = f"""
    SELECT {_FILE_COLS}
    FROM files f
    {where_sql}
    ORDER BY {order_sql(order_by, FILE_ORDER, "f.id")}
    LIMIT :limit OFFSET :offset
    """
    page_params = dict(params, limit=page_size, offset=(page - 1) * page_size)
    rows = db.session.execute(text(page_sql), page_params).all()

    items: List[File] = []
    files_by_pk: Dict[int, File] = {}
    for r in rows:
        f = _build_file(r, include_filepath=True)
        f.apps_loaded = [] if want_apps else None
        items.append(f)
        if want_apps:
            files_by_pk[int(r.id)] = f
    if want_apps and files_by_pk:
        _hydrate_file_apps(
            list(files_by_pk.keys()), files_by_pk,
            with_titledb=want_apps_titledb,
            titledb_sel=apps_titledb_sel,
            with_title=want_apps_title,
            title_sel=apps_title_sel,
            with_versions=want_apps_versions,
            with_latest_owned=want_apps_latest,
        )
    if want_library and items:
        _hydrate_file_libraries(items)
    return FileConnection(total=int(total), items=items)


# ------------- libraries, tasks, stats -------------

def _hydrate_file_libraries(files: List[File]) -> None:
    """Attach each file's library root. The table holds a handful of rows, so read it
    whole rather than building an IN list."""
    by_id = {int(r.id): Library(id=strawberry.ID(str(r.id)), path=r.path,
                                last_scan=_iso(r.last_scan))
             for r in db.session.execute(text(
                 "SELECT id, path, last_scan FROM libraries")).all()}
    for f in files:
        f.library_loaded = by_id.get(f.library_id)


def resolve_libraries(*, ctx: GraphQLContext, info) -> List[Library]:
    if not sees_admin(ctx):
        return []
    rows = db.session.execute(text(
        "SELECT id, path, last_scan FROM libraries ORDER BY id")).all()
    return [Library(id=strawberry.ID(str(r.id)), path=r.path,
                    last_scan=_iso(r.last_scan))
            for r in rows]


def resolve_task_history(*, limit: int, ctx: GraphQLContext, info) -> "List[TaskHistoryEntry]":
    """The most recent completed top-level operations, newest first. Admin only,
    like the live task queue itself."""
    if not sees_admin(ctx):
        return []
    from .types import TaskHistoryEntry
    rows = db.session.execute(text(
        "SELECT id, task_name, summary, completed_at FROM task_history "
        "ORDER BY completed_at DESC LIMIT :limit"
    ), {"limit": max(1, min(limit, 100))}).all()
    return [TaskHistoryEntry(id=strawberry.ID(str(r.id)), task_name=r.task_name,
                             summary=r.summary, completed_at=_iso(r.completed_at))
            for r in rows]


def resolve_duplicate_file_groups(*, ctx: GraphQLContext, info) -> "List[DuplicateFileGroup]":
    """Apps with more than one physical file attached. Admin only, like `files`
    itself - deliberately a plain ORM query rather than the selective-hydration
    machinery the rest of this module uses, since duplicate groups are normally few,
    not library-sized."""
    if not sees_admin(ctx):
        return []
    import titles as titles_lib
    from library import duplicate_file_groups as _duplicate_file_groups
    from library import duplicate_winner_with_preferences
    from settings import get_settings
    from .filters import AppType
    from .types import DuplicateFileGroup

    dup_settings = get_settings()['library']['management'].get('duplicates', {})
    prefer_larger = dup_settings.get('prefer_larger_on_tie', False)
    compression_preference = dup_settings.get('compression_preference', 'none')

    # Unlike `files`, this resolver never ran its File objects through
    # _hydrate_file_apps - so `apps` (and therefore each app's icon/name via `title`)
    # always came back empty, even though the JS requests them for every group's rows.
    files_sel = Selection.from_info(info).child("files")
    apps_sel = files_sel.child("apps")
    want_apps = files_sel.has("apps")
    want_title = want_apps and apps_sel.has("title")
    title_sel = apps_sel.child("title")

    groups = []
    files_by_pk: Dict[int, File] = {}
    for app, files in _duplicate_file_groups():
        title_info = titles_lib.get_game_info(app.title.title_id) or {}
        if app.app_type == 'DLC':
            app_name = (titles_lib.get_game_info(app.app_id) or {}).get('name')
        else:
            app_name = title_info.get('name')
        # Same decision the automatic pass would make with the configured tie-break
        # preferences - shown as a recommendation, never applied on its own: a person
        # still has to act on it (or pick a different file) from this list.
        winner = duplicate_winner_with_preferences(
            files, prefer_larger_on_tie=prefer_larger,
            compression_preference=compression_preference)
        built_files = [_build_file(f, include_filepath=True) for f in files]
        if want_apps:
            for bf, orig in zip(built_files, files):
                bf.apps_loaded = []
                files_by_pk[int(orig.id)] = bf
        groups.append(DuplicateFileGroup(
            title_id=app.title.title_id,
            title_name=title_info.get('name'),
            app_id=app.app_id,
            app_type=AppType(app.app_type),
            app_name=app_name,
            files=built_files,
            recommended_keep_id=strawberry.ID(str(winner.id)) if winner else None,
        ))
    if want_apps and files_by_pk:
        _hydrate_file_apps(list(files_by_pk.keys()), files_by_pk,
                           with_title=want_title, title_sel=title_sel)
    return groups


def resolve_unused_language_packs(*, ctx: GraphQLContext, info) -> "List[LanguagePackGroup]":
    """Owned language packs in a language not chosen. Admin only; a plain ORM pass like
    `resolve_outdated_update_groups` - there are few of them."""
    if not sees_admin(ctx):
        return []
    import titles as titles_lib
    from library import unused_language_pack_groups
    from .types import LanguagePackGroup

    file_sel = Selection.from_info(info).child("files")
    want_apps = file_sel.has("apps")
    groups = []
    files_by_pk: Dict[int, File] = {}
    for app, name, language, files in unused_language_pack_groups():
        title_id = app.title.title_id
        built = [_build_file(f, include_filepath=True) for f in files]
        if want_apps:
            for bf, orig in zip(built, files):
                bf.apps_loaded = []
                files_by_pk[int(orig.id)] = bf
        groups.append(LanguagePackGroup(
            title_id=title_id,
            title_name=(titles_lib.get_game_info(title_id) or {}).get('name'),
            app_id=str(app.app_id).upper(), app_name=name, language=language, files=built))
    if want_apps and files_by_pk:
        apps_sel = file_sel.child("apps")
        _hydrate_file_apps(list(files_by_pk.keys()), files_by_pk,
                           with_title=apps_sel.has("title"), title_sel=apps_sel.child("title"))
    return groups


def resolve_outdated_update_groups(*, ctx: GraphQLContext, info) -> "List[OutdatedUpdateGroup]":
    """Titles with more than one owned Update version. Admin only, same shape of
    query as `resolve_duplicate_file_groups` - a plain ORM pass, since there are
    normally few groups, not library-sized."""
    if not sees_admin(ctx):
        return []
    import titles as titles_lib
    from library import outdated_update_groups as _outdated_update_groups
    from .types import OutdatedUpdateFile, OutdatedUpdateGroup

    # Same gap as resolve_duplicate_file_groups: neither keepFiles nor remove.file ever
    # got run through _hydrate_file_apps, so `apps` always came back empty here too.
    top_sel = Selection.from_info(info)
    keep_sel = top_sel.child("keepFiles")
    remove_file_sel = top_sel.child("remove").child("file")
    apps_sel = keep_sel.child("apps") if keep_sel.has("apps") else remove_file_sel.child("apps")
    want_apps = keep_sel.has("apps") or remove_file_sel.has("apps")
    want_title = want_apps and apps_sel.has("title")
    title_sel = apps_sel.child("title")

    groups = []
    files_by_pk: Dict[int, File] = {}
    for app, keep_files, remove_entries in _outdated_update_groups():
        title_info = titles_lib.get_game_info(app.title.title_id) or {}
        built_keep = [_build_file(f, include_filepath=True) for f in keep_files]
        built_remove = [OutdatedUpdateFile(version=str(v), file=_build_file(f, include_filepath=True))
                        for v, f in remove_entries]
        if want_apps:
            for bf, orig in zip(built_keep, keep_files):
                bf.apps_loaded = []
                files_by_pk[int(orig.id)] = bf
            for entry, (_, orig) in zip(built_remove, remove_entries):
                entry.file.apps_loaded = []
                files_by_pk[int(orig.id)] = entry.file
        groups.append(OutdatedUpdateGroup(
            title_id=app.title.title_id,
            title_name=title_info.get('name'),
            newest_version=str(app.app_version),
            keep_files=built_keep,
            remove=built_remove,
        ))
    if want_apps and files_by_pk:
        _hydrate_file_apps(list(files_by_pk.keys()), files_by_pk,
                           with_title=want_title, title_sel=title_sel)
    return groups


# Files > Compress / Combine work, by task: the stage name Pending shows for it.
_FILE_OPERATIONS = {'compress_file': 'compress', 'decompress_file': 'decompress',
                    'split_file': 'split', 'combine_title': 'combine'}


def _file_operations_in_flight() -> Dict[int, List[str]]:
    """file id -> the operations queued or running on it: a compress, decompress or split
    names its file; a combine names its game, so it counts for every file of that game."""
    rows = db.session.execute(text(
        "SELECT task_name, input_json FROM tasks WHERE status IN ('pending', 'running', "
        "'waiting_for_children') AND task_name IN ('compress_file', 'decompress_file', "
        "'split_file', 'combine_title')")).fetchall()
    ops: Dict[int, List[str]] = {}
    titles: Dict[str, str] = {}
    for name, raw in rows:
        try:
            data = json.loads(raw or '{}')
        except ValueError:
            continue
        if name == 'combine_title' and data.get('title_id'):
            titles[str(data['title_id']).upper()] = 'combine'
        elif data.get('file_id') is not None:
            ops.setdefault(int(data['file_id']), []).append(_FILE_OPERATIONS[name])
    if titles:
        marks = ', '.join(f':t{i}' for i in range(len(titles)))
        found = db.session.execute(text(
            "SELECT DISTINCT af.file_id FROM app_files af JOIN apps a ON a.id = af.app_id "
            f"JOIN titles t ON t.id = a.title_id WHERE upper(t.title_id) IN ({marks})"),
            {f't{i}': tid for i, tid in enumerate(titles)}).fetchall()
        for (file_id,) in found:
            ops.setdefault(int(file_id), []).append('combine')
    return ops


# Tasks already walking a file down its stages: while one holds a file, its quick
# identify/organize stages are in hand and not shown (they flickered in and out).
_PIPELINE_TASKS = ('process_file', 'process_file_organize', 'process_file_verify')


def _files_in_pipeline() -> set:
    rows = db.session.execute(text(
        "SELECT input_json FROM tasks WHERE status IN ('pending', 'running', "
        "'waiting_for_children') AND task_name IN ('process_file', "
        "'process_file_organize', 'process_file_verify')")).fetchall()
    held = set()
    for (raw,) in rows:
        try:
            file_id = json.loads(raw or '{}').get('file_id')
        except ValueError:
            continue
        if file_id is not None:
            held.add(int(file_id))
    return held


# A title with an owned file in one of these library folders (the Library's folder
# filter, one folder or several).
_IN_FOLDER = ("EXISTS (SELECT 1 FROM apps fap JOIN app_files faf ON faf.app_id = fap.id "
              "JOIN files ffl ON ffl.id = faf.file_id WHERE fap.title_id = {title} "
              "AND ffl.library_id IN ({folders}))")

# The Library's File check filter: containers.verification's statuses in four groups,
# written on the verdict columns (first rule wins there, so the groups never overlap).
# VALID holds VALID and SIGNATURE_OK, MODIFIED holds MODIFIED and REPACK, DAMAGED holds
# CORRUPT and SIGNATURE_FAILED, UNCHECKED is a file no check has given a verdict yet.
FILE_CHECK_CONDITIONS = {
    'VALID': "(ckf.signature_valid = 1 AND (ckf.hash_valid IS NULL OR ckf.hash_valid = 1))",
    'MODIFIED': "((ckf.hash_valid = 0 AND ckf.hash_modified = 1) "
                "OR (ckf.signature_valid = 0 AND ckf.hash_valid = 1))",
    'DAMAGED': "((ckf.hash_valid = 0 AND (ckf.hash_modified IS NULL OR ckf.hash_modified = 0)) "
               "OR (ckf.signature_valid = 0 AND ckf.hash_valid IS NULL))",
    'UNCHECKED': "(ckf.signature_valid IS NULL AND (ckf.hash_valid IS NULL OR ckf.hash_valid = 1))",
}
_HAS_CHECKED_FILE = ("EXISTS (SELECT 1 FROM apps cap JOIN app_files caf ON caf.app_id = cap.id "
                     "JOIN files ckf ON ckf.id = caf.file_id WHERE cap.title_id = {title} "
                     "AND ({conditions}))")


def _folder_and_check_clauses(ctx, title, library_id, library_ids, file_checks, where, params):
    """The Library's folder filter (one folder or several: any of them) and its File
    check filter (a game with a file in any of the chosen groups). The File check is
    for whoever reads the admin pages - the files' verdicts are theirs to see - and is
    left out for anyone else, as an unknown group is."""
    folders = []
    for value in ([library_id] if library_id is not None else []) + list(library_ids or []):
        try:
            folder = int(value)
        except (TypeError, ValueError):
            continue
        if folder not in folders:
            folders.append(folder)
    folders = folders[:100]
    if folders:
        marks = ",".join(f":folder_{i}" for i in range(len(folders)))
        where.append(_IN_FOLDER.format(title=title, folders=marks))
        params.update({f"folder_{i}": folder for i, folder in enumerate(folders)})
    if not file_checks or not sees_admin(ctx):
        return
    conditions = [FILE_CHECK_CONDITIONS[c] for c in dict.fromkeys(str(c).upper() for c in file_checks)
                  if c in FILE_CHECK_CONDITIONS]
    if conditions:
        where.append(_HAS_CHECKED_FILE.format(title=title, conditions=" OR ".join(conditions)))


def resolve_pending_files(*, ctx: GraphQLContext, info, limit: int = 500) -> "PendingFileList":
    """Every file the automatic pipeline still owes work to, given the settings
    right now. Admin only - walks every tracked file's identify/organize/verify/
    compress stages against `tasks.STAGES`, the exact predicates the background
    pipeline itself uses, so this never drifts from what a scheduled pass would
    actually pick up."""
    from .types import PendingFileEntry, PendingFileList
    if not sees_admin(ctx):
        return PendingFileList(total=0, items=[])
    import tasks as tasks_mod
    from db import Files
    from settings import get_settings

    mgmt = get_settings()['library']['management']
    # Same gap as the duplicates/outdated-updates resolvers: `apps` on each entry's
    # `file` always came back empty, so Pending's rows never showed a cover either.
    file_sel = Selection.from_info(info).child("items").child("file")
    apps_sel = file_sel.child("apps")
    want_apps = file_sel.has("apps")
    want_title = want_apps and apps_sel.has("title")
    title_sel = apps_sel.child("title")

    want_items = Selection.from_info(info).has("items")
    ops = _file_operations_in_flight()
    held = _files_in_pipeline()
    limit = max(1, min(int(limit or 500), 2000))
    # The Files page folds one game's pending files into a single row; the count says
    # the same thing the list does, so one map query - file id to its title - folds
    # the total the same way (a file without a title counts on its own).
    title_by_file = {row[0]: row[1] for row in db.session.execute(
        text("SELECT af.file_id, a.title_id FROM app_files af JOIN apps a ON a.id = af.app_id"))}
    counted_titles = set()
    total = 0
    entries = []
    files_by_pk: Dict[int, File] = {}
    for file in Files.query.all():
        stages = [stage.name for stage in tasks_mod.STAGES if stage.applies(file, mgmt)]
        if file.id in held:
            stages = [s for s in stages if s not in ('identify', 'organize')]
        # What Files > Compress / Combine queued for it by hand, still on its way.
        stages += [op for op in ops.get(file.id, ()) if op not in stages]
        if stages:
            title = title_by_file.get(file.id)
            if title is None or title not in counted_titles:
                if title is not None:
                    counted_titles.add(title)
                total += 1
            # The tile asks for the count only: nothing to build then.
            if not want_items or len(entries) >= limit:
                continue
            built = _build_file(file, include_filepath=True)
            if want_apps:
                built.apps_loaded = []
                files_by_pk[file.id] = built
            entries.append(PendingFileEntry(stages=stages, file=built))
    if want_apps and files_by_pk:
        _hydrate_file_apps(list(files_by_pk.keys()), files_by_pk,
                           with_title=want_title, title_sel=title_sel)
    return PendingFileList(total=total, items=entries)


_TASK_COLS = """
t.id AS id, t.parent_id AS parent_id, t.task_name AS task_name, t.status AS status,
t.completion_pct AS completion_pct, t.exit_code AS exit_code,
t.error_message AS error_message, t.created_at AS created_at,
t.started_at AS started_at, t.completed_at AS completed_at, t.run_after AS run_after,
t.input_json AS input_json, t.output_json AS output_json, t.worker_id AS worker_id,
f.filepath AS filepath
"""

# File tasks label themselves with a filename rather than a row id, so the path is joined
# in rather than looked up per task - a page of 500 tasks would otherwise be 500 queries.
_TASK_FROM = """
FROM tasks t LEFT JOIN files f ON f.id = json_extract(t.input_json, '$.file_id')
"""


def _build_task(row, *, with_children: bool) -> Task:
    import tasks as tasks_mod
    m = row._mapping
    try:
        input_data = json.loads(m['input_json']) if m['input_json'] else {}
    except ValueError:
        input_data = {}
    # Set even when the join found nothing - see _file_label on why presence matters.
    input_data.setdefault('filepath', m['filepath'])
    return Task(
        id=strawberry.ID(str(m['id'])),
        parent_id=strawberry.ID(str(m['parent_id'])) if m['parent_id'] is not None else None,
        task_name=m['task_name'],
        display_name=tasks_mod.task_display_name(m['task_name'], input_data),
        worker_id=m['worker_id'],
        status=TaskStatus(m['status']),
        completion_pct=m['completion_pct'] or 0,
        exit_code=m['exit_code'],
        error_message=m['error_message'],
        created_at=m['created_at'],
        started_at=m['started_at'],
        completed_at=m['completed_at'],
        run_after=m['run_after'],
        input=m['input_json'],
        output=m['output_json'],
        children_loaded=[] if with_children else None,
    )


def _hydrate_task_children(tasks: List[Task]) -> None:
    """One batched SELECT for the sub-tasks of every task on the page."""
    parent_pks = [int(t.id) for t in tasks]
    params = {f"p_{i}": pk for i, pk in enumerate(parent_pks)}
    placeholders = ",".join(f":p_{i}" for i in range(len(parent_pks)))
    rows = db.session.execute(text(f"""
    SELECT {_TASK_COLS} {_TASK_FROM}
    WHERE t.parent_id IN ({placeholders})
    ORDER BY t.id
    """), params).all()
    by_parent: Dict[int, List[Task]] = {}
    for r in rows:
        by_parent.setdefault(int(r.parent_id), []).append(
            _build_task(r, with_children=False))
    for t in tasks:
        t.children_loaded = by_parent.get(int(t.id), [])


def resolve_tasks(*, status: Optional[TaskStatus], task_name: Optional[str],
                   include_children: bool, limit: int,
                   ctx: GraphQLContext, info) -> List[Task]:
    """Top-level tasks newest first, mirroring what /api/tasks lists."""
    if not sees_admin(ctx):
        return []
    limit = max(1, min(limit, 500))
    sel = Selection.from_info(info)

    params: dict = {"limit": limit}
    where = [] if include_children else ["t.parent_id IS NULL"]
    if status:
        params["status"] = status.value
        where.append("t.status = :status")
    if task_name:
        # An unregistered name can never match, and returning [] for it is
        # indistinguishable from "no tasks yet" - so a typo says so.
        import tasks as tasks_mod
        if task_name not in tasks_mod.TASK_REGISTRY:
            raise UnknownTaskName(f"No task named {task_name!r} is registered.")
        params["task_name"] = task_name
        where.append("t.task_name = :task_name")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    rows = db.session.execute(text(f"""
    SELECT {_TASK_COLS} {_TASK_FROM}{where_sql}
    ORDER BY t.created_at DESC, t.id DESC
    LIMIT :limit
    """), params).all()

    want_children = sel.has("children")
    tasks = [_build_task(r, with_children=want_children) for r in rows]
    if want_children and tasks:
        _hydrate_task_children(tasks)
    return tasks


def resolve_task(task_id: str, ctx: GraphQLContext, info) -> Optional[Task]:
    if not sees_admin(ctx):
        return None
    sel = Selection.from_info(info)
    row = db.session.execute(text(f"SELECT {_TASK_COLS} {_TASK_FROM} WHERE t.id = :id"),
                             {"id": task_id}).first()
    if not row:
        return None
    want_children = sel.has("children")
    task = _build_task(row, with_children=want_children)
    if want_children:
        _hydrate_task_children([task])
    return task


def resolve_workers(*, ctx: GraphQLContext, info) -> List[Worker]:
    """The worker pool as it stands in this process, with what each worker is running."""
    import app as app_mod

    if not sees_admin(ctx):
        return []
    pool = app_mod.pool
    if pool is None:
        return []

    running = {}
    if Selection.from_info(info).has("currentTask"):
        rows = db.session.execute(text(
            f"SELECT {_TASK_COLS} {_TASK_FROM} "
            "WHERE t.status = 'running' AND t.worker_id IS NOT NULL")).all()
        running = {r._mapping['worker_id']: _build_task(r, with_children=False)
                   for r in rows}

    return [
        Worker(id=worker_id, pid=proc.pid, alive=proc.is_alive(),
               current_task=running.get(worker_id))
        for worker_id, (proc, _stop_event) in sorted(pool.workers.items())
    ]


def resolve_stats(*, ctx: GraphQLContext, info) -> LibraryStats:
    """Library-wide aggregates. Every branch is selection-gated, so a dashboard tile
    asking for one number runs one aggregate rather than all of them."""
    if not ctx.can_shop:
        return LibraryStats()
    sel = Selection.from_info(info)
    stats = LibraryStats()

    # Files: one scan covers every scalar file aggregate.
    if any(sel.has(f) for f in
           ("totalFiles", "totalSize", "identifiedFiles", "unidentifiedFiles")):
        if sees_admin(ctx):
            r = db.session.execute(text("""
            SELECT COUNT(*), COALESCE(SUM(size), 0), COALESCE(SUM(identified), 0)
            FROM files""")).first()
            stats.total_files, stats.total_size, stats.identified_files = (
                int(r[0]), int(r[1]), int(r[2]))
            stats.unidentified_files = stats.total_files - stats.identified_files

    if sel.has("totalTitles"):
        stats.total_titles = int(db.session.execute(text(
            "SELECT COUNT(*) FROM titledb.titles")).scalar() or 0)

    # Completeness is only meaningful for a title that is owned, so all three figures
    # come off the same owned-titles scan.
    if any(sel.has(f) for f in ("ownedTitles", "completeTitles", "upToDateTitles", "currentTitles")):
        r = db.session.execute(text("""
        SELECT COUNT(*), COALESCE(SUM(complete), 0), COALESCE(SUM(up_to_date), 0),
               COALESCE(SUM(up_to_date AND complete), 0)
        FROM main.titles WHERE have_base = 1""")).first()
        stats.owned_titles, stats.complete_titles, stats.up_to_date_titles, stats.current_titles = (
            int(r[0]), int(r[1]), int(r[2]), int(r[3]))

    if sel.has("outdatedDlc") or sel.has("missingDlc"):
        r = db.session.execute(text("""
        SELECT COALESCE(SUM(owned_v IS NULL AND NOT upcoming), 0),
               COALESCE(SUM(owned_v IS NOT NULL AND known > owned_v), 0)
        FROM (SELECT MAX(CAST(a.app_version AS INTEGER)) AS known,
                     MAX(CASE WHEN a.owned THEN CAST(a.app_version AS INTEGER) END) AS owned_v,
                     MIN(""" + _DLC_UPCOMING + " OR " + _dlc_unused_language() + """) AS upcoming
              FROM apps a JOIN main.titles t ON t.id = a.title_id
              WHERE a.app_type = :dlc AND t.have_base = 1
              GROUP BY a.app_id)"""), {"dlc": "DLC"}).first()
        stats.missing_dlc, stats.outdated_dlc = int(r[0]), int(r[1])

    if any(sel.has(f) for f in ("totalApps", "ownedApps")):
        r = db.session.execute(text(
            "SELECT COUNT(*), COALESCE(SUM(owned), 0) FROM apps")).first()
        stats.total_apps, stats.owned_apps = int(r[0]), int(r[1])

    if sees_admin(ctx) and sel.has("filesByExtension"):
        stats.files_by_extension = _sized_count_by(
            "SELECT COALESCE(extension, ''), COUNT(*), COALESCE(SUM(size), 0) "
            "FROM files GROUP BY extension ORDER BY COUNT(*) DESC")

    if sel.has("appsByType"):
        # Apps are metadata rows, so there are no bytes to report - what a bucket can
        # say instead is how much of it the library actually holds.
        stats.apps_by_type = [
            AppTypeCount(key=str(r[0]), count=int(r[1]), owned=int(r[2]))
            for r in db.session.execute(text(
                "SELECT app_type, COUNT(*), COALESCE(SUM(owned), 0) FROM apps "
                "GROUP BY app_type ORDER BY app_type")).all()]

    if sees_admin(ctx) and sel.has("filesByLibrary"):
        stats.files_by_library = _sized_count_by("""
        SELECT l.path, COUNT(f.id), COALESCE(SUM(f.size), 0)
        FROM libraries l LEFT JOIN files f ON f.library_id = l.id
        GROUP BY l.id, l.path ORDER BY l.id""")

    if sees_admin(ctx) and sel.has("libraryFolders"):
        stats.library_folders = _library_folders(ctx)

    if sees_admin(ctx) and sel.has("filesByVerificationStatus"):
        buckets = {status: [0, 0] for status in VerificationStatus}
        for sig, hashed, modified, count, size in db.session.execute(text("""
        SELECT signature_valid, hash_valid, hash_modified, COUNT(*),
               COALESCE(SUM(size), 0)
        FROM files GROUP BY 1, 2, 3""")).all():
            bucket = buckets[VerificationStatus(status_of(sig, hashed, modified))]
            bucket[0] += int(count)
            bucket[1] += int(size)
        stats.files_by_verification_status = [
            VerificationStatusCount(status=status, count=count, size=size)
            for status, (count, size) in buckets.items()]

    return stats


def _library_folders(ctx) -> list:
    """Statistics > Space: each library folder with its games, files, bytes and the free
    space of its disk. A collaborator gets the folders' names, never their paths."""
    import shutil
    from .types import LibraryFolderStats
    from app import library_folders
    names = {f['id']: f['name'] for f in library_folders()}
    rows = db.session.execute(text("""
        SELECT l.id, l.path, COUNT(f.id), COALESCE(SUM(f.size), 0),
               (SELECT COUNT(DISTINCT ap.title_id) FROM apps ap
                  JOIN app_files af ON af.app_id = ap.id JOIN files fl ON fl.id = af.file_id
                 WHERE fl.library_id = l.id AND ap.owned = 1)
        FROM libraries l LEFT JOIN files f ON f.library_id = l.id
        GROUP BY l.id, l.path ORDER BY l.path""")).all()
    out = []
    for lib_id, path, files, size, games in rows:
        try:
            usage = shutil.disk_usage(path)
            free, disk = usage.free, usage.total
        except OSError:
            free = disk = None
        name = names.get(lib_id) or os.path.basename(os.path.normpath(path)) or path
        out.append(LibraryFolderStats(id=int(lib_id), name=name,
                                      path=path if ctx.can_admin else None,
                                      games=int(games or 0), files=int(files), size=int(size),
                                      free=free, total=disk))
    return out


def _sized_count_by(sql: str) -> List[SizedCountByKey]:
    return [SizedCountByKey(key=str(r[0]), count=int(r[1]), size=int(r[2]))
            for r in db.session.execute(text(sql)).all()]


def resolve_app(app_pk: str, ctx: GraphQLContext, info) -> Optional[App]:
    """Single app by primary key. Delegates to the list resolver so every nested field
    hydrates exactly as it does under `apps`."""
    if not ctx.can_shop:
        return None
    conn = resolve_apps(
        owned=None, app_type=None, filter=None, up_to_date=None, complete=None,
        search=None, order_by=None, group_by_app_id=False,
        page=1, page_size=1, ctx=ctx, info=info, only_pk=app_pk,
    )
    return conn.items[0] if conn.items else None


def resolve_file(file_pk: str, ctx: GraphQLContext, info) -> Optional[File]:
    """Single file by primary key, hydrated as under `files`."""
    if not sees_admin(ctx):
        return None
    conn = resolve_files(filter=None, page=1, page_size=1, ctx=ctx, info=info,
                         only_pk=file_pk)
    return conn.items[0] if conn.items else None
