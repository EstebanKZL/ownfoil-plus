"""Strawberry GraphQL types for ownfoil.

Batch-loaded fields use `null` to mean "not loaded on this path, or not exposed to
this role" and `[]` to mean "loaded, and there is nothing". The two are not the same
thing, and no client can tell them apart from the value alone - so every such field
says in its description which paths hydrate it.
"""
import json
from enum import Enum

import strawberry
from .context import sees_admin
from strawberry import Private
from strawberry.types import Info
from typing import List, Optional
from typing_extensions import Annotated

import media
from db import Media, verification_status

from .docs import arg, desc, described, described_field
from .filters import (
    AppFilter, AppType, FileFilter, VerificationStatus, match_app, match_file,
)
from .scalars import BigInt

# Arguments shared by the nested list fields, annotated once so `Title.apps` and
# `File.apps` describe them identically.
NestedAppTypes = Annotated[Optional[List[AppType]], arg(
    "Restrict to these kinds of content. A bare value is coerced to a one-element "
    "list; an empty list is no constraint.")]
NestedAppFilter = Annotated[Optional[AppFilter], arg(
    "Field-level predicates, applied in memory to the already-loaded list. Same "
    "semantics as the SQL the top-level `apps` query runs.")]
NestedFileFilter = Annotated[Optional[FileFilter], arg(
    "Field-level predicates, applied in memory to the already-loaded list. Same "
    "semantics as the SQL the top-level `files` query runs.")]


def decode_json_list(value) -> Optional[List[str]]:
    if value is None:
        return None
    if isinstance(value, list):
        return [str(x) for x in value]
    try:
        decoded = json.loads(value)
    except (TypeError, ValueError):
        return None
    if isinstance(decoded, list):
        return [str(x) for x in decoded]
    return None


@described(strawberry.type)
class Ownership:
    """What the library holds for a title. Null on a title the library has never
    seen - which is a different statement from all three flags being false."""
    have_base: bool = desc("The base game is in the library. A title can own DLC or "
                           "updates without this, if the base file was never added.")
    up_to_date: bool = desc("No newer UPDATE version is known than the highest one "
                            "owned. False also when nothing is owned at all.")
    complete: bool = desc("Every DLC titledb attributes to this title is owned.")
    dlc_owned: Optional[int] = desc(
        "How many of this title's DLC the library has (any version).", default=None)
    dlc_total: Optional[int] = desc(
        "How many DLC this title has, owned or not.", default=None)


@described(strawberry.type)
class Library:
    """A configured library root. Admin only - the path is filesystem layout."""
    id: strawberry.ID = desc("Primary key of the library row.")
    path: str = desc("Absolute path of the library root on the server's filesystem.")
    last_scan: Optional[str] = desc(
        "When this root was last scanned, ISO 8601. Null if it never has been.",
        default=None)


@described(strawberry.enum)
class TaskStatus(Enum):
    """Every state a task row can be in. Cancelling deletes the row rather than
    adding a terminal state, so there is no CANCELLED member."""
    PENDING = strawberry.enum_value(
        "pending", description="Queued, not yet picked up by a worker.")
    RUNNING = strawberry.enum_value(
        "running", description="Claimed by a worker and executing now.")
    WAITING_FOR_CHILDREN = strawberry.enum_value(
        "waiting_for_children",
        description="Its own work is done; it stays open until its sub-tasks finish.")
    COMPLETED = strawberry.enum_value(
        "completed", description="Finished successfully.")
    FAILED = strawberry.enum_value(
        "failed", description="Raised, or was interrupted by a worker restart. "
                              "Failed tasks persist until purged by hand.")


@described(strawberry.type)
class Task:
    """A queued, running or finished background job."""
    id: strawberry.ID = desc("Primary key of the task row.")
    task_name: str = desc("Which registered task this is, e.g. `scan_library`. The "
                          "name determines the shape of `input`.")
    display_name: str = desc(
        "Human-readable label built from `taskName` and `input`, e.g. `Compress "
        "game.nsp`. Falls back to the humanised task name when the input no longer "
        "matches what the task expects.")
    status: TaskStatus = desc("Where the task is in its lifecycle.")
    completion_pct: int = desc("Progress, 0-100. Only tasks that report progress "
                               "move it off 0 before finishing.", default=0)
    exit_code: Optional[int] = desc(
        "0 on success, non-zero on failure. Null while the task has not finished.",
        default=None)
    error_message: Optional[str] = desc(
        "Why the task failed. Null unless `status` is FAILED.", default=None)
    created_at: Optional[str] = desc("When the task was enqueued, ISO 8601.",
                                     default=None)
    started_at: Optional[str] = desc(
        "When a worker claimed it, ISO 8601. Null while PENDING.", default=None)
    completed_at: Optional[str] = desc(
        "When it reached a terminal state, ISO 8601. Null until then.", default=None)
    run_after: Optional[str] = desc(
        "Earliest time this task may start, ISO 8601 - set on work that is "
        "deliberately deferred. Null for tasks eligible immediately.", default=None)
    parent_id: Optional[strawberry.ID] = desc(
        "The task that spawned this one. Null for top-level tasks, which are the "
        "only ones `tasks` returns unless `includeChildren` is set.", default=None)
    worker_id: Optional[int] = desc(
        "Which worker process claimed this task. Null until a worker picks it up.",
        default=None)
    input: Optional[str] = desc(
        "The task's arguments, as a JSON object string. JSON rather than a typed "
        "field because the payload shape differs per task name, and the schema "
        "cannot describe a union of every registered task's input.", default=None)
    output: Optional[str] = desc(
        "Whatever the task recorded on finishing, as a JSON string. Null until it "
        "finishes, and for tasks that report nothing.", default=None)

    children_loaded: Private[Optional[List["Task"]]] = None

    @described_field
    def children(self) -> Optional[List["Task"]]:
        """Sub-tasks spawned by this one, e.g. the per-library `scan_library` jobs
        under a `scan_libraries`. Only hydrated when selected; null otherwise."""
        return self.children_loaded


@described(strawberry.type)
class Worker:
    """One task worker subprocess in the pool."""
    id: int = desc("The worker's number in the pool, matching `Task.workerId`.")
    pid: Optional[int] = desc(
        "Operating system process id, or null if the process never started.",
        default=None)
    alive: bool = desc("Whether the process is still running.", default=False)
    current_task: Optional[Task] = desc(
        "The task this worker is executing right now, or null if it is idle.",
        default=None)


@described(strawberry.type)
class TaskHistoryEntry:
    """One completed top-level operation - a scan, a verify pass, a titledb update,
    a manual action, and so on. Not one row per file: the frequent per-file work a
    scan or verify pass spawns underneath is deliberately left out, so this stays a
    short "what happened recently" list rather than a full audit trail. Bounded to
    the most recent entries - see `resolve_task_history`."""
    id: strawberry.ID = desc("Unique per entry. Not a Task id - the task itself is "
                             "long gone by the time this is written.")
    task_name: str = desc("The underlying task name, e.g. 'verify_library'.")
    summary: str = desc("The same human-readable label the Tasks page shows while "
                        "the operation is still running, e.g. 'Verify library files'.")
    completed_at: str = desc("ISO 8601, UTC, when the operation finished.")


@described(strawberry.type)
class AppTypeCount:
    """Apps of one type, split by whether the library holds them. Both figures rather
    than one: a bucket counting only owned apps cannot say what is missing, and one
    counting everything cannot say what is there."""
    key: str = desc("The app type grouped on: `BASE`, `UPDATE` or `DLC`.")
    count: int = desc("App rows of this type, owned or not.")
    owned: int = desc("How many of them are backed by at least one file.", default=0)


@described(strawberry.type)
class SizedCountByKey:
    """A bucket whose rows are files, so the bytes they account for are meaningful."""
    key: str = desc("The value grouped on, e.g. a file extension or a library path.")
    count: int = desc("How many files fell into this bucket.")
    size: BigInt = desc("Total bytes of the files in this bucket.", default=0)


@described(strawberry.type)
class LibraryFolderStats:
    """One library folder: its games, files, bytes and the free space of its disk."""
    id: int = desc("The library's id - what the Library's folder filter takes.")
    name: str = desc("The folder's own name (with its parent's when two share one).")
    path: Optional[str] = desc("Its path on the server. Admins only: null for a "
                               "collaborator, who sees the folder's name.", default=None)
    games: int = desc("Titles with at least one owned file in the folder.", default=0)
    files: int = desc("Files in the folder.", default=0)
    size: BigInt = desc("Bytes of those files.", default=0)
    free: Optional[BigInt] = desc("Free bytes on the folder's disk; null when it can't "
                                  "be read (an offline mount).", default=None)
    total: Optional[BigInt] = desc("The size of the folder's disk; null when it can't be "
                                   "read.", default=None)


@described(strawberry.type)
class VerificationStatusCount:
    """Files sharing one verification verdict. Typed rather than a `SizedCountByKey`
    so the bucket can be handed straight back to `files(filter: {verificationStatus:})`
    without a string round-trip."""
    status: VerificationStatus = desc("The verdict this bucket groups on.")
    count: int = desc("How many files carry it.")
    size: BigInt = desc("Total bytes of the files in this bucket.", default=0)


@described(strawberry.type)
class LibraryStats:
    """Library-wide aggregates, for dashboards. Each field is computed only when
    selected, so asking for one count does not pay for the others. The file-level
    figures are admin only and read 0 for any other role."""
    total_files: int = desc("Files tracked in the library. Admin only.", default=0)
    total_size: BigInt = desc("Total bytes of every tracked file. Admin only.",
                              default=0)
    identified_files: int = desc(
        "Files matched to an app. Admin only.", default=0)
    unidentified_files: int = desc(
        "`totalFiles` minus `identifiedFiles` - files ownfoil could not match, which "
        "is the queue of things needing attention. Admin only.", default=0)
    total_titles: int = desc(
        "Titles in the titledb catalogue - the whole known universe of games, not "
        "the ones owned. Compare `ownedTitles`.", default=0)
    owned_titles: int = desc(
        "Titles whose base game is in the library.", default=0)
    complete_titles: int = desc(
        "Owned titles whose DLC set is complete. Counted over owned titles only, so "
        "it never exceeds `ownedTitles`.", default=0)
    up_to_date_titles: int = desc(
        "Owned titles carrying the latest known update. Counted over owned titles "
        "only, so it never exceeds `ownedTitles`.", default=0)
    current_titles: int = desc(
        "Owned titles with nothing missing: the latest update and every DLC - what "
        "the Library calls \"up to date\".", default=0)
    outdated_dlc: int = desc(
        "DLC of owned games that the library has, with a newer version it doesn't: "
        "pending DLC updates.", default=0)
    missing_dlc: int = desc(
        "DLC of owned games with no version in the library.", default=0)
    total_apps: int = desc(
        "App rows, owned or not: every base, update and DLC ownfoil knows about for "
        "the titles it tracks.", default=0)
    owned_apps: int = desc("App rows backed by at least one file.", default=0)
    files_by_extension: Optional[List[SizedCountByKey]] = desc(
        "File count and bytes per extension, most files first. Admin only; null for "
        "any other role.", default=None)
    apps_by_type: Optional[List[AppTypeCount]] = desc(
        "App count per type (BASE/UPDATE/DLC), owned and total. No byte totals: apps "
        "are metadata rows, and the files behind them are counted by "
        "`filesByExtension`.", default=None)
    library_folders: Optional[List[LibraryFolderStats]] = desc(
        "Each library folder with its games, files, bytes and the free space of its disk. "
        "Admins and collaborators; null for any other role.", default=None)
    files_by_library: Optional[List[SizedCountByKey]] = desc(
        "File count and bytes per configured library root, keyed by path. Includes "
        "roots holding nothing. Admin only; null for any other role.", default=None)
    files_by_verification_status: Optional[List[VerificationStatusCount]] = desc(
        "File count and bytes per `File.verificationStatus`, best verdict first and "
        "`UNVERIFIED` last. Always all seven buckets, empty ones included - the set is "
        "closed, and `CORRUPT: 0` says something a missing bucket does not. Note "
        "`SIGNATURE_OK` and `SIGNATURE_FAILED` can only be non-zero while verification "
        "runs at `signature` depth. Admin only; null for any other role.", default=None)


def _bundle_contents(f):
    """What a bundle holds, one entry per content - BASE, then UPDATE, then each DLC."""
    from db import db
    from sqlalchemy import text
    kinds = [row[0] for row in db.session.execute(text(
        "SELECT a.app_type FROM app_files af JOIN apps a ON a.id = af.app_id WHERE af.file_id = :f"),
        {'f': int(f.id)})]
    order = {'BASE': 0, 'UPDATE': 1, 'DLC': 2}
    return sorted((k for k in kinds if k in order), key=order.get) or None


@described(strawberry.type)
class DownloadableFile:
    """The minimal, shop-safe slice of `File` a download button needs - see
    `App.downloadableFile`. Never carries filename, folder, or anything else `File`
    itself exposes only to an admin."""
    id: strawberry.ID = desc("Same id `files { id }` would give an admin for the "
                             "same file - what the download route takes.")
    size: Optional[BigInt] = desc("Bytes on disk, same figure `files { size }` would give an admin.", default=None)
    verification_status: VerificationStatus = desc(
        "Same computed verdict as `File.verificationStatus`.")
    format: Optional[str] = desc(
        "The file's format from its extension, upper case: NSP, NSZ, XCI or XCZ.", default=None)
    contents: Optional[List[str]] = desc(
        "For a file holding several contents (a bundle), one entry per content: BASE, "
        "UPDATE, then each DLC. Null for an ordinary file.", default=None)
    keep: bool = desc("Kept on purpose: an older update never deleted as old.", default=False)


@described(strawberry.type)
class File:
    """One file on disk that ownfoil tracks. The whole type is admin only - the
    `files` query returns nothing at all for any other role."""
    id: strawberry.ID = desc("Primary key of the file row.")
    library_id: int = desc("Which configured library root this file sits under. "
                           "`library` resolves the root itself.")
    filename: str = desc("File name with extension, no directory part.")
    folder: Optional[str] = desc(
        "Directory holding the file, relative to its library root. Null for a file "
        "sitting at the root itself.", default=None)
    extension: Optional[str] = desc(
        "Lowercase extension without the dot, e.g. `nsp`, `nsz`.", default=None)
    size: Optional[BigInt] = desc(
        "Size in bytes. A 64-bit scalar, because game files routinely exceed the "
        "2^31 a GraphQL `Int` can carry.", default=None)
    compressed: bool = desc(
        "The file is in a compressed container (NSZ/XCZ) rather than NSP/XCI.",
        default=False)
    multicontent: bool = desc(
        "The file carries more than one app - a bundle of base plus updates or DLC. "
        "`apps` lists them and `nbContent` counts them.", default=False)
    nb_content: int = desc("How many apps this file carries; 1 for an ordinary file.",
                           default=0)
    download_count: int = desc("How many times a shop client has downloaded it.",
                               default=0)
    identified: bool = desc(
        "Ownfoil-Plus worked out which app(s) this file contains. Unidentified files stay "
        "in the library but cannot be served meaningfully.", default=False)
    identification_type: Optional[str] = desc(
        "How the file was identified - by reading the file's own metadata, or by "
        "parsing its name. Null while unidentified.", default=None)
    identification_error: Optional[str] = desc(
        "Why identification failed, if it did. Null otherwise.", default=None)
    identification_attempts: int = desc(
        "How many times identification has been tried. Rises only on failure; a "
        "large value means a file that keeps refusing to identify.", default=0)
    organized: bool = desc(
        "The file sits where the configured naming template says it should. False "
        "means a re-organize would move or rename it.", default=False)
    keep: bool = desc(
        "Kept on purpose: an older update that is never deleted as old, automatically "
        "or from Files > Outdated updates.", default=False)
    signature_valid: Optional[bool] = desc(
        "Whether every NCA header signature checked out, and the container decrypted "
        "with the configured keys. `true` means the signature is Nintendo's, "
        "`false` means re-signed, which a repack commonly is. "
        "Null means never verified.", default=None)
    hash_valid: Optional[bool] = desc(
        "Whether every NCA's content hashed to what its name and CNMT claim. "
        "`true` means integrity of the content is verified valid. "
        "Null unless verification ran at `hash` depth.", default=None)
    hash_modified: Optional[bool] = desc(
        "Splits a `hashValid: false` in two. `true` means the failing contents are still "
        "filed under exactly the names the container's CNMT records, so they were "
        "rewritten in place rather than damaged or swapped. Null when the contents were "
        "never hashed, and on rows verified before this was recorded.", default=None)
    verification_error: Optional[str] = desc(
        "List of verification errors, if anything. Null when the file passed or was "
        "never checked.", default=None)
    verified_at: Optional[str] = desc(
        "When verification last ran. The verdicts describe the bytes as of then; a "
        "change on disk clears all four fields.", default=None)
    mtime: Optional[float] = desc(
        "Filesystem modification time, Unix epoch seconds. Rewritten by a copy or a "
        "re-organize, so it is not a reliable 'when did I get this'.", default=None)
    added_at: Optional[str] = desc(
        "When ownfoil first saw this file. Distinct from `mtime`, which a re-organize "
        "or a copy rewrites - sort by this for a 'recently added' view.", default=None)
    filepath: Optional[str] = desc(
        "Absolute path on the server. Admin only - null for any other role, since it "
        "exposes filesystem layout.", default=None)

    # Apps linked to this file via the app_files m2m table. Eagerly batch-loaded
    # by resolvers; None means "not exposed for this path/role".
    apps_loaded: Private[Optional[List["App"]]] = None
    library_loaded: Private[Optional[Library]] = None

    @described_field
    def verification_status(self) -> VerificationStatus:
        """`signatureValid`, `hashValid` and `hashModified` read as one label - which of
        them matters depends on the others, and a client that reasons about them
        separately gets it wrong. `filter: {verificationStatus:}` selects on the same
        rule."""
        return VerificationStatus(verification_status(self))

    @described_field
    def library(self) -> Optional[Library]:
        """The library root this file was found under. Admin only."""
        return self.library_loaded

    @described_field
    def apps(
        self,
        app_type: NestedAppTypes = None,
        filter: NestedAppFilter = None,
    ) -> Optional[List["App"]]:
        """The apps this file carries, across the app_files m2m. Usually one; more for
        a multicontent bundle. Admin only, and only hydrated under the top-level
        `files` query.

        Unlike `Title.apps` this takes no `owned` argument: an app is owned exactly
        when it has files, so everything reachable from a file is owned by
        construction and the filter could only ever return all of them or none.
        `filter: {owned: ...}` is still accepted here - the input type is shared with
        `Title.apps` - and is subject to the same tautology."""
        if self.apps_loaded is None:
            return None
        return [a for a in self.apps_loaded if match_app(a, None, filter, app_type)]


@described(strawberry.type)
class AppVersion:
    """One known version of the content an app represents, with ownership attached."""
    version: int = desc("The version number, as Nintendo counts them: 0 for a launch "
                        "release, then multiples of 65536.")
    owned: bool = desc("This exact version is in the library.")
    release_date: Optional[str] = desc(
        "When this version shipped, as titledb reports it. Null when unknown.",
        default=None)
    display_version: Optional[str] = desc(
        "The human-readable version string a game's own Control NCA reports (e.g. "
        "\"1.2.0\"), as distinct from `version`'s raw Nintendo counter. Read from the "
        "file itself at identification time, so it is null until a file carrying this "
        "exact version has been identified at least once since this field was added - "
        "and always null for a DLC, which ships no Control NCA.", default=None)


@described(strawberry.type)
class TitledbVersion:
    """A version titledb knows about, with no ownership attached - this is catalogue
    data, and it exists for titles the library has never seen."""
    version: int = desc("The version number, as Nintendo counts them.")
    release_date: Optional[str] = desc(
        "When this version shipped. Null when titledb does not say.", default=None)
    required_firmware: Optional[str] = desc(
        "The console firmware this version needs, as 23.0.1 - its cnmt's "
        "requiredSystemVersion. Null when titledb does not say (often the case for a "
        "base game).", default=None)


@described(strawberry.type)
class TitledbDlc:
    """A DLC titledb attributes to a title, again independent of ownership."""
    app_id: str = desc("The DLC's own 16-hex-digit application id - the title id's "
                       "first thirteen digits plus one, then this DLC's index.")
    version: Optional[int] = desc(
        "Highest version titledb knows for this DLC. Null when it says nothing.",
        default=None)
    titledb: Optional["Title"] = desc(
        "The DLC's own catalogue metadata - its name and art, which is what a "
        "'missing DLC' list needs to show. Null when titledb has no entry for it.",
        default=None)
    language: Optional[str] = desc(
        "When this DLC is a language pack (or voice-over / commentary pack), the "
        "two-letter code of its language, read from its catalogue name - when the "
        "query asks for `titledb { name }`. Null for any other DLC.", default=None)
    unused_language: bool = desc(
        "A language pack in a language not chosen in Settings > Library: not counted "
        "as missing. Always false while no language is chosen.", default=False)


@described(strawberry.type)
class App:
    """One piece of installable content: a base game, an update, or a DLC. An app is
    a (application id, version) pair, and it is `owned` exactly when a file carries
    it."""
    id: strawberry.ID = desc("Primary key of the app row.")
    title_id: str = desc("The 16-hex-digit id of the title this belongs to, uppercase "
                         "and ending in `000`. Equal to `appId` only for a BASE app.")
    app_id: str = desc("This content's own 16-hex-digit application id: the title id "
                       "itself for BASE, its trailing `000` replaced by `800` for "
                       "UPDATE, and its first thirteen digits plus one followed by a "
                       "per-DLC index for DLC. `AppType` spells each case out.")
    app_version: int = desc(
        "The content version, as an integer - the same quantity `AppVersion.version` "
        "reports. Stored as text in the database, so it is cast on the way out; a "
        "non-numeric value reads as 0, matching what SQL comparisons on it do.")
    app_type: AppType = desc("Which kind of content this app is.")
    owned: bool = desc(
        "At least one file in the library carries this app. Under "
        "`apps(groupByAppId: true)` this is group-level: true when any version of the "
        "app id is owned, even though the item shown is the highest version.")
    release_date: Optional[str] = desc(
        "When this version shipped. Populated for UPDATE rows; null on BASE and DLC "
        "rows, whose date lives on `titledb.releaseDate`.", default=None)
    display_version: Optional[str] = desc(
        "Same human-readable string as `AppVersion.displayVersion`, for this app's "
        "own version - see that field for when it is null.", default=None)

    title: Optional["Title"] = desc(
        "The parent title, so a card built from an app can show the title's name and "
        "ownership without a second round trip - and so a file list can name the game "
        "behind an UPDATE file, whose own titledb row usually does not exist. "
        "Hydrated by the `apps` and `files` queries. Null under `Title.apps`, where "
        "the parent already is the title, and for apps reached as a file's back-link "
        "under `apps { files { apps } }`.", default=None)

    versions: Optional[List[AppVersion]] = desc(
        "Every version known for the content this app represents: for BASE apps that "
        "means the title's UPDATE apps (a Switch update ships under its own app id), "
        "for anything else the versions of this same app id. Ascending. Hydrated by "
        "the `apps`, `title`, `titles` and `files` queries; null for apps reached as a "
        "file's back-link under `apps { files { apps } }`.", default=None)

    latest_owned_version: Optional[AppVersion] = desc(
        "The newest owned version behind this app, keyed the same way `versions` "
        "is: for a BASE app, the highest owned UPDATE (null if only the base "
        "itself is owned); for anything else, the highest owned row sharing this "
        "app id (null if none is owned at all). Hydrated alongside `versions`; "
        "null for apps reached as a file's back-link under `apps { files { apps "
        "} }`.", default=None)

    # Eagerly batch-loaded by the apps/titles resolvers (admin only). None means
    # "not exposed for this role"; an empty list means "exposed but no files".
    files_loaded: Private[Optional[List[File]]] = None
    titledb_loaded: Private[Optional["Title"]] = None

    @described_field
    def files(self, filter: NestedFileFilter = None, *, info: Info = None) -> Optional[List[File]]:
        """The files that carry this app - more than one when the same content sits in
        the library twice. Admin only: null for any other role, and null for apps
        reached as a file's back-link (the recursion stops there).

        Checks admin access itself rather than trusting files_loaded alone: that field
        also gets populated for a shop-only viewer who requests `downloadableFile`
        (see that field's own docstring) - if this resolver only checked "is there
        data," asking for both fields in the same query would leak the full File
        objects (filepath included) to a non-admin viewer.
        """
        if self.files_loaded is None:
            return None
        if info is not None and not sees_admin(info.context):
            return None
        return [f for f in self.files_loaded if match_file(f, filter)]

    @described_field
    def downloadable_file(self) -> Optional["DownloadableFile"]:
        """The id, size, and verification status of this app's first owned file - the
        minimum a download button needs, visible to any shop-access viewer (not just
        an admin, unlike `files`). Deliberately narrow: never exposes filename, folder,
        or any other detail `files` carries. Null when nothing is owned."""
        if not self.files_loaded:
            return None
        f = self.files_loaded[0]
        return DownloadableFile(id=f.id, size=f.size,
                                verification_status=VerificationStatus(verification_status(f)),
                                format=(f.extension or '').upper() or None,
                                contents=_bundle_contents(f) if getattr(f, 'multicontent', False) else None,
                                keep=bool(getattr(f, 'keep', False)))

    @described_field
    def titledb(self) -> Optional["Title"]:
        """Titledb entry keyed by this app's app_id (the DLC's own metadata for
        DLC apps, the parent title's metadata for BASE apps, often null for
        UPDATE apps not present in titledb). Not hydrated for apps reached as a
        file's back-link under `apps { files { apps } }`."""
        return self.titledb_loaded

    @described_field
    def download_url(self) -> Optional[str]:
        """Where to download this app, as a path on this server. Unlike `files` it is
        not admin only - it is what a shop client reads the catalogue for.

        Names the same file `downloadableFile` already describes (this app's first
        owned file) - no separate dedup-preference logic between several copies of
        the same app, unlike upstream's token-based version of this field. Served
        through the same existing `/api/get_game/<id>` route this fork's shop
        clients (Tinfoil, Sphaira) already use for `downloadableFile.id`, keyed by
        the file's own primary key rather than an opaque per-file token. Null for an
        app no file carries, and for apps reached as a file's back-link under
        `apps { files { apps } }`."""
        if not self.files_loaded:
            return None
        return f"/api/get_game/{self.files_loaded[0].id}"

    @described_field
    def download_size(self) -> Optional[BigInt]:
        """Size in bytes of the file `downloadUrl` points at.

        Named after `downloadUrl` rather than called `size`, because an app can be
        carried by several files: this describes the one that URL resolves to, not
        the app. A 64-bit scalar for the same reason `File.size` is one. Null exactly
        when `downloadUrl` is null. Not admin only - a shop client needs it to check
        it has room for the download before starting one."""
        if not self.files_loaded:
            return None
        return self.files_loaded[0].size

    @described_field
    def download_extension(self) -> Optional[str]:
        """Container of the file `downloadUrl` points at: lowercase, no dot, e.g.
        `nsp`, `nsz`, `xci`, `xcz`.

        Null exactly when `downloadUrl` is null. Not admin only: the download itself
        is served without a filename, so this is the only thing telling a client
        which container it is about to read."""
        if not self.files_loaded:
            return None
        return self.files_loaded[0].extension


@described(strawberry.enum)
class ImageSize(Enum):
    """Which rendition of an artwork slot to link - the same four sizes Local
    artworks (Settings) stores on disk, matching upstream's own enum of the same
    name. Requesting a size Local artworks hasn't rendered yet (or at all, when it's
    off) still returns a URL: the server renders it from the original on first
    request, or falls back to the raw titledb hotlink at its native size."""
    ORIGINAL = strawberry.enum_value(
        media.ORIGINAL,
        description="The artwork exactly as retrieved, at its native size.")
    THUMB = strawberry.enum_value(
        media.THUMB,
        description="The smallest rendition - a list thumbnail's size.")
    CLIENT = strawberry.enum_value(
        media.CLIENT,
        description="The size `iconUrl`/`bannerUrl`/`screenshots` link to. The "
                    "right default for a game card or detail page.")
    SCREEN = strawberry.enum_value(
        media.SCREEN,
        description="The largest rendition - full-screen artwork.")


@described(strawberry.type)
class Image:
    """One rendition of an artwork slot."""
    url: str = desc("Where to fetch this rendition from.")
    size: ImageSize = desc("Which rendition `url` points at.")
    local: bool = desc(
        "`url` is served by this install's own Local artworks store. False means "
        "it's the raw titledb hotlink instead - which happens whenever Local "
        "artworks is off, or hasn't retrieved this slot yet - and `size` is then "
        "always ORIGINAL regardless of what was asked for, since a hotlink offers "
        "no other rendition to fall back to.")
    width: Optional[int] = desc(
        "Pixel width of this rendition, when known. Null for a hotlink, whose "
        "dimensions this install has never downloaded the bytes to measure.",
        default=None)
    height: Optional[int] = desc(
        "Pixel height of this rendition, when known. Null for a hotlink, for the "
        "same reason as `width`.", default=None)


def _resolve_image(title_id, kind, position, media_row, fallback_url, size) -> Optional["Image"]:
    """Shared by `Title.icon`/`Title.banner`: `media_row` is the `Media` row for this
    slot when Local artworks has a local copy (carrying its filename and the
    original's stored dimensions), `fallback_url` is the raw titledb hotlink (already
    local-substituted at the CLIENT rendition when `media_row` is set, so it is only
    read here when `media_row` is None)."""
    if media_row is not None:
        size_value = size.value
        width = height = None
        if media_row.width and media_row.height:
            if size_value == media.ORIGINAL:
                width, height = media_row.width, media_row.height
            else:
                width, height = media.fit((media_row.width, media_row.height), media.box(kind, size_value))
        return Image(
            url=media.url_for(title_id, kind, position, size_value, media_row.filename),
            size=size, local=True, width=width, height=height)
    if fallback_url:
        return Image(url=fallback_url, size=ImageSize.ORIGINAL, local=False, width=None, height=None)
    return None


@described(strawberry.type)
class Title:
    """A game, as the titledb catalogue describes it - which exists whether or not
    anything is owned. Everything from `name` down is metadata passed through from
    titledb, merged across its sources at import time; ownership lives on
    `ownership` and `apps`."""
    title_id: strawberry.ID = desc("The 16-hex-digit title id, uppercase.")
    source: str = desc(
        "Which metadata source won for this title: `titledb` for the downloaded "
        "catalogue, `custom` when a local override supplies the values.")
    name: Optional[str] = desc("The game's name. Null for a title no source names.",
                               default=None)
    banner_url: Optional[str] = desc("URL of the wide banner artwork.", default=None)
    icon_url: Optional[str] = desc("URL of the square icon artwork.", default=None)
    front_box_art: Optional[str] = desc("URL of the box art.", default=None)
    description: Optional[str] = desc("Long-form store description.", default=None)
    intro: Optional[str] = desc("Short tagline, where the store has one.", default=None)
    developer: Optional[str] = desc("Studio that made the game.", default=None)
    publisher: Optional[str] = desc("Publisher of record.", default=None)
    release_date: Optional[str] = desc(
        "Original release date as titledb reports it - the format is the catalogue's, "
        "not a normalized one, so sort with `orderBy: {field: RELEASE_DATE}` rather "
        "than parsing it.", default=None)
    category: Optional[List[str]] = desc(
        "Genre tags. Stored JSON-encoded, so `TitleFilter.category` takes a "
        "`StringListFilter` whose operators name elements.", default=None)
    is_demo: Optional[str] = desc(
        "Whether the entry is a demo, as titledb spells it - a string, not a boolean, "
        "because the catalogue is not consistent about it.", default=None)
    nsu_id: Optional[str] = desc("Nintendo eShop identifier, where one is known.",
                                 default=None)
    number_of_players: Optional[str] = desc(
        "Supported player count, as titledb spells it.", default=None)
    parent_id: Optional[str] = desc(
        "Title id this entry belongs under, for regional variants that share a game.",
        default=None)
    rank: Optional[str] = desc("Store popularity rank, where the catalogue has one.",
                              default=None)
    rating: Optional[str] = desc("Age rating value for `region`.", default=None)
    rating_content: Optional[List[str]] = desc(
        "Content descriptors behind the rating, e.g. violence.", default=None)
    region: Optional[str] = desc("Primary region this entry describes.", default=None)
    regions: Optional[List[str]] = desc("Every region the title released in.",
                                        default=None)
    languages: Optional[List[str]] = desc("Languages the title supports.",
                                          default=None)
    language: Optional[str] = desc("Primary language of this catalogue entry.",
                                   default=None)
    rights_id: Optional[str] = desc("Rights id, as used by the content's DRM.",
                                    default=None)
    size: Optional[str] = desc(
        "Install size as titledb reports it - a string, unlike `File.size`, because "
        "the catalogue value is not reliably numeric. Sorting by SIZE casts it.",
        default=None)
    version: Optional[str] = desc(
        "Latest version titledb records for the title. `availableVersions` is the "
        "full list.", default=None)
    nca_key: Optional[str] = desc(
        "Title key from the catalogue (`key` upstream), where present.", default=None)
    ids: Optional[List[str]] = desc(
        "Every application id the catalogue associates with this title.", default=None)
    ownership: Optional[Ownership] = desc(
        "What the library holds for this title. Null for a title that is only in the "
        "catalogue - which is why it is not three booleans on this type.", default=None)

    # Eagerly batch-loaded by the titles resolver. None means "not exposed for
    # this role"; an empty list means "exposed but no apps". Hidden from the
    # schema via Private; clients access it through the apps() resolver below.
    apps_loaded: Private[Optional[List[App]]] = None
    available_versions_loaded: Private[Optional[List[TitledbVersion]]] = None
    available_dlc_loaded: Private[Optional[List[TitledbDlc]]] = None

    # Set by `_build_title` to the Local artworks `Media` row for this slot, when
    # there is one - carries the filename and stored dimensions `icon`/`banner`
    # need to answer a `size:` other than CLIENT. None whenever there's no local
    # copy, in which case those two resolvers fall back to `icon_url`/`banner_url`
    # above (already the raw titledb hotlink in that case - see `_local_media_urls`).
    icon_media: Private[Optional[Media]] = None
    banner_media: Private[Optional[Media]] = None

    # Screenshots have no flat URL field any more (see `screenshots()` below) - these
    # carry what it needs instead. `screenshots_loaded` is the CLIENT-rendition url
    # list `_local_media_urls` already substitutes (or the raw titledb hotlinks,
    # entry by entry, for whichever ones have no local copy); `screenshots_media` is
    # the matching `Media` row per entry (None where that entry has no local copy),
    # same index as `screenshots_loaded`.
    screenshots_loaded: Private[Optional[List[str]]] = None
    screenshots_media: Private[Optional[List[Optional[Media]]]] = None

    @described_field
    def icon(
        self,
        size: Annotated[ImageSize, arg(
            "Which rendition to link. Ignored - always ORIGINAL - when this slot "
            "has no local copy, since a titledb hotlink offers only its own "
            "native size.")] = ImageSize.CLIENT,
    ) -> Optional[Image]:
        """The square icon artwork, as one selectable rendition. Null exactly when
        `iconUrl` is - there is simply no icon known for this title."""
        return _resolve_image(self.title_id, media.ICON, 0, self.icon_media, self.icon_url, size)

    @described_field
    def banner(
        self,
        size: Annotated[ImageSize, arg(
            "Which rendition to link. Ignored - always ORIGINAL - when this slot "
            "has no local copy, since a titledb hotlink offers only its own "
            "native size.")] = ImageSize.CLIENT,
    ) -> Optional[Image]:
        """The wide banner artwork, as one selectable rendition. Null exactly when
        `bannerUrl` is - there is simply no banner known for this title."""
        return _resolve_image(self.title_id, media.BANNER, 0, self.banner_media, self.banner_url, size)

    @described_field
    def screenshots(
        self,
        size: Annotated[ImageSize, arg(
            "Which rendition to link. Ignored - always ORIGINAL - for an entry with "
            "no local copy, since a titledb hotlink offers only its own native "
            "size.")] = ImageSize.CLIENT,
    ) -> Optional[List[Image]]:
        """Store screenshots, in the catalogue's own order. Null when the title has
        none at all; an individual entry is never null, so the list index is each
        screenshot's own position."""
        urls = self.screenshots_loaded
        if urls is None:
            return None
        media_rows = self.screenshots_media or []
        out = []
        for i, url in enumerate(urls):
            row = media_rows[i] if i < len(media_rows) else None
            image = _resolve_image(self.title_id, media.SCREENSHOT, i, row, url, size)
            if image is not None:
                out.append(image)
        return out

    @described_field
    def available_versions(self) -> Optional[List[TitledbVersion]]:
        """Every version titledb knows for this title, ascending. Unlike
        `apps { versions }` this does not need the title to be in the library, so a
        catalogue or wishlist view can show what a title would involve owning."""
        return self.available_versions_loaded

    @described_field
    def required_firmware(self) -> Optional[str]:
        """The console firmware the newest version of this title needs, as 23.0.1 -
        the one an up-to-date install asks for. Null when titledb does not say."""
        for version in reversed(self.available_versions_loaded or []):
            if version.required_firmware:
                return version.required_firmware
        return None

    @described_field
    def available_dlc(self) -> Optional[List[TitledbDlc]]:
        """Every DLC titledb attributes to this title, whether or not it is owned -
        the answer to "what am I missing" for a title the library has never seen."""
        return self.available_dlc_loaded

    @described_field
    def apps(
        self,
        owned: Annotated[Optional[bool], arg(
            "Restrict to owned or unowned apps. Omit for both - which is what makes "
            "'what am I missing' answerable.")] = None,
        app_type: NestedAppTypes = None,
        filter: NestedAppFilter = None,
    ) -> Optional[List[App]]:
        """The base, update and DLC apps ownfoil tracks for this title - including
        unowned ones, which is what makes "what am I missing" answerable. Null when
        not hydrated on this path or not exposed to this role."""
        if self.apps_loaded is None:
            return None
        return [a for a in self.apps_loaded if match_app(a, owned, filter, app_type)]


@described(strawberry.type)
class TitleConnection:
    """One page of titles."""
    total: int = desc("Titles matching the query across every page, before paging. "
                      "Computed only when selected.")
    items: List[Title] = desc("The titles on the requested page.")


@described(strawberry.type)
class AppConnection:
    """One page of apps."""
    total: int = desc("Apps matching the query across every page, before paging - "
                      "distinct app ids under `groupByAppId: true`. Computed only "
                      "when selected.")
    items: List[App] = desc("The apps on the requested page.")


@described(strawberry.type)
class FileConnection:
    """One page of files."""
    total: int = desc("Files matching the query across every page, before paging. "
                      "Computed only when selected.")
    items: List[File] = desc("The files on the requested page.")


@described(strawberry.type)
class DuplicateFileGroup:
    """Files that are all attached to the same app - typically two or more physical
    copies of the same content, most often from re-downloading something already
    owned. Admin only, like `File` itself. `resolveDuplicateFiles` acts on one."""
    title_id: str = desc("The title this app belongs to.")
    title_name: Optional[str] = desc(
        "The title's display name, if titledb has one.", default=None)
    app_id: str = desc("The app id every file in this group is attached to.")
    app_type: AppType = desc("Base, Update, or DLC.")
    app_name: Optional[str] = desc(
        "The app's own display name - the DLC's name, for a DLC, or the title's own "
        "name for a base game or update.", default=None)
    files: List[File] = desc("Every physical file currently attached to this app.")
    recommended_keep_id: Optional[strawberry.ID] = desc(
        "Which file `automaticDuplicateWinner`-style logic would keep, honoring the "
        "configured tie-break preferences (library.management.duplicates). Null when "
        "the group can't be decided safely right now - some copy is unverified, "
        "modified, or signature-only, or the tie survives every configured "
        "preference - and a person has to look at `files` and choose.", default=None)


@described(strawberry.type)
class OutdatedUpdateFile:
    """One removable file under `OutdatedUpdateGroup.remove`, paired with the app
    version it was attached to - a file carries no version of its own, only the apps
    it was identified as, so this is how the group lists which version is which."""
    version: str = desc("The owned update version this file was attached to.")
    file: File = desc("The file itself, older than the group's `newestVersion`.")


@described(strawberry.type)
class OutdatedUpdateGroup:
    """A title with more than one owned Update version: the newest version's files
    against every older owned version's files that cleanup
    (`library.management.delete_older_updates`) would consider removing. Admin only,
    like `DuplicateFileGroup`."""
    title_id: str = desc("The title every file in this group belongs to.")
    title_name: Optional[str] = desc(
        "The title's display name, if titledb has one.", default=None)
    newest_version: str = desc("The newest owned update's app version.")
    keep_files: List[File] = desc("Files under the newest owned update version.")
    remove: List[OutdatedUpdateFile] = desc(
        "Files under an older owned update version, identified and not part of a "
        "multi-content bundle - the ones safe to remove, each paired with its own "
        "(older) version.")


@described(strawberry.type)
class LanguagePackGroup:
    """An owned DLC that is a language pack in a language not in use (Settings >
    Library), with its files that may go - identified, not inside a multi-content
    file and not kept on purpose. Admin only."""
    title_id: str = desc("The game this DLC belongs to.")
    title_name: Optional[str] = desc("The game's display name, if titledb has one.", default=None)
    app_id: str = desc("The DLC's own application id.")
    app_name: Optional[str] = desc("The DLC's catalogue name.", default=None)
    language: str = desc("Two-letter code of the pack's language, read from its name.")
    files: List[File] = desc("The DLC's files that may be deleted.")


@described(strawberry.type)
class PendingFileEntry:
    """One file with pipeline work still due, and which stage(s) are waiting on it."""
    stages: List[str] = desc(
        "Which pipeline stages this file still needs, in pipeline order, e.g. "
        "['verify', 'compress']. Only stages a stuck or newly-scanned file would "
        "still be waiting on - a stage already satisfied, or turned off in "
        "Settings, never appears.")
    file: File = desc("The file waiting on those stages.")


@described(strawberry.type)
class PendingFileList:
    """Every file the automatic pipeline still owes work to, given the current
    settings - not a queue of currently-running tasks, a *lack* of one: a file with
    no task working on it right now that the next scheduled pass would pick up."""
    total: int = desc("How many files are pending.")
    items: List[PendingFileEntry] = desc("The first `limit` pending files, in id order.")
