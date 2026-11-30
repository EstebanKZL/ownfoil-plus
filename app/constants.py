import os

# Version of the shop-facing API (the OPTIONS handshake on `/` and the discovery
# reply) that Tinfoil/Sphaira-family clients speak against - distinct from the
# package version, which changes every release. Bump this only if that wire
# format itself changes in a way a client needs to react to.
API_PROTOCOL_VERSION = 1

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('OWNFOIL_DATA_DIR') or os.path.join(APP_DIR, 'data')
CONFIG_DIR = os.environ.get('OWNFOIL_CONFIG_DIR') or os.path.join(APP_DIR, 'config')
DB_FILE = os.path.join(CONFIG_DIR, 'ownfoil.db')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'settings.yaml')
KEYS_FILE = os.path.join(CONFIG_DIR, 'keys.txt')
SECRET_KEY_FILE = os.path.join(CONFIG_DIR, '.secret_key')
ALEMBIC_DIR = os.path.join(APP_DIR, 'migrations')
ALEMBIC_CONF = os.path.join(ALEMBIC_DIR, 'alembic.ini')
TITLEDB_DIR = os.path.join(DATA_DIR, 'titledb')
MEDIA_DIR = os.path.join(DATA_DIR, 'media')
TITLEDB_RELEASE_URL = 'https://github.com/a1ex4/ownfoil/releases/download/titledb'
TITLEDB_DEFAULT_FILES = [
    'cnmts.json',
    'versions.json',
    'languages.json',
]
TITLES_DB_FILE = os.path.join(CONFIG_DIR, 'titles.db')
OWNFOIL_DB = 'sqlite:///' + DB_FILE

# Port the web server listens on, and the UDP port LAN discovery answers requests on -
# the same port by convention, so a console only needs to know this one number.
HTTP_PORT = 8465
DISCOVERY_PORT = 8465
DISCOVERY_REQUEST = b'OWNFOIL_DISCOVER'
DISCOVERY_MAGIC = 'OWNFOIL'

# Color styles of the web UI (static/css/tokens.css); the admin picks the default one.
APPEARANCE_STYLES = ('ownfoil', 'neon', 'joycon')
DEFAULT_APPEARANCE_STYLE = 'joycon'

# Global file watcher defaults
DEFAULT_WATCHER = {"enabled": True, "polling_interval": 60}

DEFAULT_SETTINGS = {
    "library": {
        "paths": ["/games"],
        "watcher": dict(DEFAULT_WATCHER),
        "management": {
            "compression": {
                "enabled": False,
                "level": 18,
                "long_distance": False,
                "mode": "auto",
                "block_size_exponent": 20,
                "threads": 0,
                # Files > Compression and Files > Combine: delete each original once the
                # new file is verified (off: both stay, the duplicate settings decide).
                "delete_originals": True,
            },
            "verification": {
                "enabled": True,
                "depth": "hash",
            },
            "delete_older_updates": False,
            # "I have a Switch 2": its games (title ids 04...) show as missing in Sagas and
            # Upcoming releases too. Off, only the ones you have show.
            "switch2": False,
            # The languages in use: a DLC that is a language pack or commentary in
            # another language isn't missing (dlc_languages.py). Empty: every DLC counts.
            "dlc_languages": [],
            "organizer": {
                "enabled": False,
                "remove_empty_folders": False,
                "windows_compatible": False,
                "clean_names": False,
                # Take a game's NFO, SFV and proof files along when it is moved
                # (library.move_companion_files).
                "move_companions": True,
                "show_background_image": True,
                # The verification marks (valid / repack / corrupt ...) beside the files
                # on the game page and in the List view; each user may choose otherwise.
                "show_verification": True,
                "name_region": "",
                "name_language": "",
                "templates": {
                    "base": "{titleName}/{titleName} [{appId}][v{appVersion}]",
                    "update": "{titleName}/{titleName} [{appId}][v{appVersion}]",
                    "dlc": "{titleName}/{appName} [{appId}][v{appVersion}]",
                    "multi": "{titleName}/{titleName} [{titleId}]"
                }
            },
            "web_downloads": {
                "enabled": False,
            },
            "duplicates": {
                "auto_resolve": False,
                "prefer_multicontent": False,
                "prefer_larger_on_tie": False,
                "compression_preference": "none",
            }
        }
    },
    "titles": {
        "language": "en",
        "region": "US",
    },
    "local_media": {
        "enabled": True,
    },
    "shop": {
        # Off (Services): consoles (Tinfoil, Sphaira, CyberFoil) are turned away; the web
        # library keeps working for whoever may see it.
        "enabled": True,
        "name": "",
        "host": "",
        "public": False,
        "motd": "Welcome to your own shop!",
        "clients": {
            "cyberfoil": {
                "enabled": True,
                "hauth": {},
            },
            "tinfoil": {
                "enabled": True,
                "encrypt": True,
                "clientCertPub": "-----BEGIN PUBLIC KEY-----",
                "clientCertKey": "-----BEGIN PRIVATE KEY-----",
                "hauth": {},
            },
            "sphaira": {"enabled": True,}
        }
    },
    "server": {
        "uid": "",
        # Whether migrate_legacy_shop_name (settings.py) has already run once for
        # this install - set unconditionally on the first load so a deliberate,
        # later rename back to "Ownfoil" isn't wiped out again on every restart.
        "legacy_shop_name_migrated": False,
        # The last catalogue revision the library ran with (library.CATALOGUE_REVISION):
        # the first pass of a new one doesn't announce what it adds as new.
        "catalogue_revision": 0,
        # Whether tasks.backfill_required_firmware already read the firmware each owned
        # base game / update needs from files identified before that was stored.
        "required_firmware_backfilled": False,
        # Covers read from the files once for the games already in the library (and once
        # more when console keys arrive) - tasks.backfill_file_icons.
        "file_icons_backfilled": False,
        "file_icons_backfilled_keys": False,
    },
    "services": {
        "discovery": {
            "enabled": True,
        },
    },
    "scheduler": {
        "titledb_update_interval": "12h",
    },
    # Daily maintenance window (tasks.py's scheduled_maintenance). `time` is the
    # server's local HH:MM; `verify_all` re-checks every file, not just new ones.
    "maintenance": {
        "enabled": False,
        "time": "04:00",
        "scan": True,
        "verify_all": "off",
        "remove_outdated_updates": False,
        "backup": True,
        "backup_keep": 7,
    },
    # Push notifications (see notifications.py). Off until a provider is set up.
    "notifications": {
        "enabled": False,
        "language": "en",
        "events": {
            "file_added": True,
            "update_available": True,
            "file_corrupt": True,
            "task_failed": True,
            "save_backup": True,
        },
        "discord": {"enabled": False, "webhook_url": ""},
        "telegram": {"enabled": False, "bot_token": "", "chat_id": ""},
        "ntfy": {"enabled": False, "server": "https://ntfy.sh", "topic": "", "token": ""},
        "webhook": {"enabled": False, "url": ""},
        "gotify": {"enabled": False, "server": "", "token": ""},
        "pushover": {"enabled": False, "user_key": "", "app_token": ""},
        "slack": {"enabled": False, "webhook_url": ""},
        # Uses the server's SMTP (SMTP_* environment variables, like account emails).
        "email": {"enabled": False, "to": ""},
    },
    "worker": {
        "count": 2,
        "group_limits": {
            "io": 1,
            # Artwork/media downloads (the 'net' group - see tasks.py's
            # `download_title_media` registration). 1 is the safe default: several
            # parallel downloads rarely help on a typical home connection and just
            # make each one slower.
            "net": 1,
        },
    },
    "appearance": {
        "default_style": DEFAULT_APPEARANCE_STYLE,
    },
    # Accounts people make themselves (accounts.py). Off: nobody can register, with the
    # form or with Google. public_url: the address links in emails point at.
    "registration": {
        "enabled": False,
        "public_url": "",
    },
    # The save vault (vault.py): JKSV's backups over WebDAV at /dav/, each user in their
    # own space with their own vault password (My account). Off until an admin turns it on.
    "vault": {
        "enabled": False,
        "keep": 0,
        # Different games each user may keep saves of (vault.game_limit_reached); 0: all.
        "max_games": 0,
        # Who may keep saves there (vault.may_use): admins, and users who aren't admins
        # (with the Backup permission).
        "admins": True,
        "users": True,
    },
}


ALLOWED_EXTENSIONS = [
    'nsp',
    'nsz',
    'xci',
    'xcz',
    # NUP: decrypted games (containers/nup.py). Read without keys; kept out of the
    # console shops, which cannot install them (db.get_filtered_files).
    'nup',
]
# Formats the shop clients (Tinfoil, Sphaira, CyberFoil) can install.
SHOP_EXTENSIONS = ('nsp', 'nsz', 'xci', 'xcz')
COMPRESS_EXT = {'nsp': 'nsz', 'xci': 'xcz'}
DECOMPRESS_EXT = {v: k for k, v in COMPRESS_EXT.items()}

# Filesystems that native OS watchers cannot reliably observe (server-side changes
# emit no inotify/FSEvents), so paths on these must be polled.
NETWORK_FSTYPES = {
    'nfs', 'nfs4', 'cifs', 'smbfs', 'smb3', 'smb2', 'afs', 'ncpfs', '9p',
    'fuse.sshfs', 'fuse.rclone', 'fuse.glusterfs', 'fuse.cephfs', 'ceph',
    'glusterfs', 'lustre', 'beegfs',
}

# GetDriveTypeW return codes that mean a locally attached volume, which
# ReadDirectoryChangesW can watch natively. Anything else (DRIVE_UNKNOWN,
# DRIVE_NO_ROOT_DIR, DRIVE_REMOTE) is polled instead.
WINDOWS_LOCAL_DRIVE_TYPES = {
    2,  # DRIVE_REMOVABLE
    3,  # DRIVE_FIXED
    5,  # DRIVE_CDROM
    6,  # DRIVE_RAMDISK
}

APP_TYPE_BASE = 'BASE'
APP_TYPE_UPD = 'UPDATE'
APP_TYPE_DLC = 'DLC'
APP_TYPE_MAP = {
    128: APP_TYPE_BASE,
    129: APP_TYPE_UPD,
    130: APP_TYPE_DLC
}

APP_TYPE_FILTERS = {
    'base': APP_TYPE_BASE,
    'update': APP_TYPE_UPD,
    'dlc': APP_TYPE_DLC,
    'multi': 'MULTI'
}

# OS-specific restricted characters, mapped to their full-width equivalents
RESTRICTED_CHARS_WINDOWS = {
    '/': '／', '\\': '＼', ':': '：', '*': '＊', '?': '？',
    '"': '＂', '<': '＜', '>': '＞', '|': '｜'
}
RESTRICTED_CHARS_UNIX = {'/': '／'}
# A Windows name cannot end with a period, only replaced as the last character
TRAILING_DOT_WINDOWS = '．'

# Windows path length limits, one char shorter than the documented values
# to account for the terminating NUL
MAX_PATH_WINDOWS = 259
MAX_DIR_PATH_WINDOWS = 247 # Directories need room for a 8.3 filename
MAX_PART_WINDOWS = 255
MIN_PART_WINDOWS = 8 # Never truncate a name below this
TRUNCATION_MARKER = '…' # Marks a name that had to be shortened
TEMPLATE_NAME_KEYS = ('titleName', 'appName') # Organizer template values shortened to fit a path
# Leaves room for a library path of ~60 characters and shortens only 0.4% of known titles.
MAX_NAME_WINDOWS = 80
COLLISION_SUFFIX_RESERVE = 4 # Room for the "(n)" suffix added on filename collisions

# Reserved names on Windows
RESERVED_NAMES_WINDOWS = {
    'con', 'prn', 'aux', 'nul', 'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9',
    'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9'
}