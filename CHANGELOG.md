# Changelog

What changed in each version of Ownfoil-Plus, newest first. It covers this fork's own
changes on top of [Ownfoil](https://github.com/a1ex4/ownfoil); see that project for its
history. Versions up to 6.2.5.50 are in [docs/CHANGELOG-old.md](docs/CHANGELOG-old.md).

## [6.2.5.68]

- **On Linux, a library with more folders than the system can watch is watched whole.**
  Linux has a limit (`fs.inotify.max_user_watches`). In 6.2.5.67 only part of such a library
  was watched, without a word in the log; before that, the server could fail to start. Now
  the log says so and that library is checked at the polling interval, like a network
  folder, so no change is missed.
- **Dependencies**: `urllib3` 2.8.1 (four security fixes, three of high severity: proxy
  headers leaked in redirects and downloads that exhaust the memory or never end), `PyYAML`
  6.0.5 (one security fix, and errors that 6.0.4 brought), `watchdog` 7.1.1 and
  `strawberry-graphql` 0.345.4.

## [6.2.5.67]

- **On Windows, the game catalogue of a new install loads.** TitleDB was downloaded and
  built, but the finished file couldn't take the place of the empty one: Windows doesn't
  replace a file that is open, and the server and its workers always have it open. The log
  said `titledb update failed at startup` and no game had a name. There the new catalogue
  is now copied into the open file, in one step: whoever is reading sees the old one or the
  new one, never half. Linux, macOS and Docker never had the problem.
- **Dependencies**: `watchdog` 7.1 (on Linux, folders copied or moved whole into a library
  are no longer missed), `strawberry-graphql` 0.345.3, `zstandard` 0.26 and `PyYAML` 6.0.4,
  and the GitHub actions that test and publish each version.

## [6.2.5.66]

- **Settings opens on a new install.** It read TitleDB's list of regions and languages from
  the data folder, which a new install doesn't have until the first download ends: right
  when the admin account has to be made, the page answered with an error 500. Until the
  list arrives it offers the default language and the ones already chosen, so nothing
  changes by saving meanwhile. The same goes for a list left half written.
- **On Windows, `ownfoil.bat` opens this project.** Running the server from Python leaves
  that file next to the data, to open it with a double click next time, but it still
  downloaded the original Ownfoil. One written by an earlier version is corrected by
  itself; one you changed is left alone. The desktop programs never used it.

The repository was also tidied, without changing the app:

- **Moved**: the screenshots, from `image/` to `docs/images/`; the changes up to 6.2.5.50,
  from this file to `docs/CHANGELOG-old.md`.
- **Removed**: `.devcontainer/`, which nothing used.
- **Guides rewritten**, shorter and without repeats: `README.md` (now with what each folder
  holds, how to test, how a version is published and what is never uploaded), `Usage.md`
  (one section per page), `Install.md` and `DOCKERHUB.md`.

## [6.2.5.65]

- **The Library filters by File check.** Admins and collaborators, with the verification
  marks on, get a *File check* group in the Library's filters: *Valid*, *Modified*,
  *Damaged* and *Not checked*, several at once. A game stays when any of its files (base,
  update or DLC) is in a chosen group, so the games to look at again - a damaged dump, a
  repack, what the checks have not reached yet - are one click away in every view, next
  to the other filters. The groups are the verification statuses themselves (Valid holds
  a full check and a signature-only one; Modified holds modified files and repacks;
  Damaged holds corrupt files and failed signatures), so every file lands in exactly one.
  GraphQL's `titles`/`apps` take `fileChecks: [String!]` (VALID, MODIFIED, DAMAGED,
  UNCHECKED); for anyone else it is left out, as the files' verdicts are not theirs to see.
- **The folder filter takes several folders.** With three or more library folders one
  folder at a time was too narrow (two disks of games, say): the folders are now chips
  that tick on and off, *All* clears them, and a game stays when it has a file in any of
  them. The choice is remembered as before. GraphQL's `titles`/`apps` take
  `libraryIds: [Int!]` beside `libraryId`.
- **A file's full path, copied from the game page.** In the game's *Files* dialog, whoever
  sees the files' names (admins and collaborators) gets a folder button on each one that
  copies its full path on the server - to find it on the disk or paste it into another
  program - and shows it on hover.

## [6.2.5.64]

- **Language packs in languages nobody here uses no longer count as missing.** Some
  games sell each extra language as a DLC of its own - a language pack, a voice-over or
  audio pack, the commentary of a football game in another language - and a game with
  nine of them could never be complete for someone who plays in one. Settings > Library
  > Languages of language packs and commentary chooses the languages in use; a DLC whose
  catalogue name plainly reads as such a pack in another language is then left out of
  the missing DLC everywhere they are counted (the complete flag and its filter, a card's
  "DLC 3/3", the missing-DLC tile, the game page, where it shows "Other language"). The
  catalogue has no field for this, so the name decides (`dlc_languages.py`): it must say
  it is a pack, in English or another catalogue language, and name exactly one language -
  "International Voice Pack", a bundle "and Language Pack" or a pack naming two languages
  stay ordinary DLC. Nothing changes until a language is chosen.
- **Files > Language packs you don't use.** With languages chosen, a new view lists the
  owned language packs in the others, to free their room: none is selected at first
  (each one is switched on by hand), *Keep this DLC* keeps one for good (the same mark as
  keeping an older update), and a file holding several contents is never listed.
- **The Library's publisher filter takes several publishers.** The box became a search
  over a checklist of the library's publishers: tick as many as wanted, or type part of a
  name and *Choose the ones found* ticks every match at once. A game page's publisher link
  still opens the Library on that one publisher; GraphQL's `titles`/`apps` take
  `publishers: [String!]` beside `publisher`.
- **One game compressed alone uses the machine's threads.** A solid compression on
  automatic threads always took 3, so compressing a single game left most of the CPU
  idle; the threads are now shared among the compressions running at once (never fewer
  than 3 each). A thread count set in Settings is still used as it is.
- **A disk that fills up says so.** A compression, decompression, Combine or Split that
  ran out of room failed with whatever the writer raised ("[Errno 28]" or a Windows
  error deep in a stack); it now fails with "Not enough free space to write <file> in
  <folder>: <n> free (about <m> needed)", and a compression that stops halfway leaves no
  partial file. Split now checks the room before writing a byte, as Combine already did.

## [6.2.5.63]

- **The server no longer restart-loops on a task queue with failed work under finished
  tasks.** Each start clears the finished and queued tasks with one bulk delete; a task
  points at its parent (`tasks.parent_id`, no ON DELETE rule) and SQLite checks it, so
  a completed parent with a failed child under it - task 6881 (failed) under 5166
  (completed) - failed the whole statement with "FOREIGN KEY constraint failed", and
  the error stopped the start. Now a finished or queued task only goes when no task that
  stays hangs under it, at any depth (one recursive query); a queued task that belongs
  to a pipeline is marked failed ("interrupted by the restart") and kept instead of
  being left to run on its own. The cleanup can no longer stop a start: it is rolled
  back and logged, and the server starts with the queue as it was. The same bulk delete
  when a parent task finishes - which is how 5166 was left behind - now takes the
  parent and everything under it in one statement.
- **Organize no longer renames the library there and back at start.** The library pass
  ran alongside the titledb update; a titledb rebuild empties the organizer's own names
  (Settings > Library > naming language) before importing them again, so files were
  named in the display language (US.es) mid-import and back in the naming language
  (US.en) by the next pass. The pass now starts after the titledb update, and while
  the naming language's names are being imported a file waits instead of taking the
  display language's name.
- **Two contents a template names alike keep apart by their id.** Two different DLC
  named the same without `{appId}` in the template (01002CC003FE700F and
  01002CC003FE7013, both "Eli Arborwood") got "(2)" - depending on which got there
  first. The second now takes its id: `Eli Arborwood [01002CC003FE7013].nsp`, the same
  on every run; a true duplicate of the same content still gets "(n)".
- **A long name is cut in its title, not its ids.** The cut with "…" for Windows-length
  paths took the end of the name, where `[TitleID][vVersion]` are, so two files of one
  game could be cut to the same name. The tags at the end now stay whole.
- **The watcher no longer queues Organize's own moves as new files.** A disk that reports
  a move as a delete plus a separate create (network shares, polling) used up the move's
  ignore mark on the delete, so the create was queued as "New file" and failed later
  with "No such file or directory" once Organize had moved it again. The create half is
  ignored too now, and a file event whose file is gone by the time its task runs is
  skipped (logged at DEBUG), not failed.
- **Long GraphQL queries go by POST.** Gunicorn refused some requests with "Request Line is
  too large (4789 > 4094)": Files batches one alias per task it is watching into a
  single query (dozens while compressing or verifying many files), and the lists that
  fetch icons do the same per title - all sent by GET. Every page now sends a query by
  POST once its URL would pass 2000 characters (`static/js/graphql.js`), short ones
  still by GET for the ETag cache, and gunicorn's `limit_request_line` is 8190.

## [6.2.5.62]

- **A DLC not out yet isn't missing.** The catalogue lists DLC as soon as they are
  announced, with their release date: one still ahead counted in *Missing DLC*, kept its
  game from being complete and showed as *Missing* on the game page, though there was
  nothing to get yet. It now counts from its release day on, and the game page says
  *Out on 12/03/2027* in its place; the card's and the page's DLC counts leave it out
  too.
- **Keep an older update on purpose.** With *Delete older updates* on, every older update
  went, even one wanted for the cheats that only work with that version. An older
  update now has a *Keep* button on its game's page (and *Keep this update* in *Files >
  Outdated updates*): kept, it is never deleted as old, automatically or by hand, until
  it is let go. Stored per file (migration `c9d0e1f2a3b6`). The first build of this
  version added that column by rebuilding the files table, which, with the foreign keys
  on, dropped every file's link to its game: games, covers and counts went missing until
  each file was identified again. The column is now added in place, and migration
  `d0e1f2a3b4c7` puts a library that was hit right - its files are identified again at
  the next start, quietly (no "file added" messages).
- **Settings reads as its options**: an explanation of more than a line or two is folded
  into an ⓘ beside the option's name, opened on hover with a mouse or on a tap on a
  phone; short ones stay in view.

## [6.2.5.61]

- **Organize on a disk that doesn't tell upper and lower case apart** (Windows, macOS,
  most NAS shares): a name that only changes its case - `zelda.nsp` to `Zelda.nsp` - was
  taken for a collision, because the disk says the new name already exists (it is the
  same file), and the game got a `(2)` copy of its own name. Its folder kept the old case
  and turned up as a change again on every run. Both are renamed in place now, through a
  temporary name, and only the folders inside the library are touched.
- **`.par2` recovery data travels with its game** when Organize moves it, as NFO and SFV
  files do.
- **A `{languages}` template field**: the game's languages as game sets write them,
  English first - `En,Ja,Fr` - from the catalogue.
- **Filter the Library by publisher**: *Filters > Publisher* takes one from the library's
  own list (typed to find it, with how many games each has), in every view; the
  publisher on a game's page leads to the same filter.
- **Settings > Titles says up to which firmware the console keys open games** (the
  newest master key revision they hold), and names the revisions that are missing or
  don't agree with the rest (damaged, or mixed in from another dump). Its messages were
  fixed English text; they now speak the 11 languages.

## [6.2.5.60]

- **The programs for Windows, macOS and Linux now reach the release.** 6.2.5.59's
  were built and passed their start-up check on every system, but couldn't be attached:
  this repository's releases are immutable, and a published release takes no new files
  (which is what keeps a download from being swapped later). The programs now go in while
  the release is still a draft - created first, then the build workflow is started for
  it, and the release is published once every program is attached. The workflow builds
  the draft's own commit and stops with a clear message for a release already published.
- The macOS build with Apple chip runs on `macos-15`: the `macos-14` runners no longer
  start.
- The Windows builds' start-up check stops the program's worker processes too before
  removing what the check created: `kill` only stopped the main one, and the workers
  still held the database open on Windows ARM.

## [6.2.5.59]

- **Ownfoil-Plus as a program for Windows, macOS and Linux**, from this version on. Each
  release brings it for Windows (x64 and ARM), macOS (Apple chip and Intel) and Linux
  (x64 and ARM 64) - no Docker or Python needed: unpack, run, and the web UI opens. Settings and library data
  live next to the program, so an update is unpacking the new version over it. Built by
  a new workflow (`desktop.yml`, PyInstaller with `packaging/ownfoil.spec`), one runner
  per system, and each program is started once and asked for its health before it's
  attached to the release, with its SHA-256. It serves with the cross-platform server on
  every system (gunicorn needs fork, which a packed program hasn't).
- The one-time pass reading covers from the files ran again at every start: its flag was
  pruned with the unknown settings. It's declared now.
- **Card view shows a game's icon when it has no banner.** Switch 2 games, and any game
  whose only artwork is the icon read from its file, showed the empty placeholder in the
  Cards view while the Compact view had their cover: the card now shows the square icon
  whole in the middle, over a blurred copy of itself.
- **The Library's View menu is gone**: it only chose the page size, which the pager's
  *Per page* already does above and below the games.
- **Saves: the game stacked and centred** - its icon large on top, the name under it,
  then how many copies and their size.
- **Settings > Library: the new path box** has the same look as the test email box.
- **List view: a game without updates reads its base game's version** (`v0`) as its
  latest, instead of "vundefined"; and the info icon beside each name is gone - the
  name itself opens the game.

## [6.2.5.58]

- **A game without a cover in the catalogue shows its own.** The official icon a game
  carries inside its file is read when the file is identified - a NUP brings it, an NSP,
  NSZ, XCI or XCZ gives it with the console keys - and stored as local artwork, so Switch
  2 games, homebrew and titles TitleDB doesn't know get a cover. The catalogue's wins
  whenever it has one (a new `extract` order for artwork: chosen, catalogue, file). The
  games already in the library are read once, at the next start.
- **Edit sets a game's cover.** *Search the eShop* finds it in the European eShop by its
  name - Switch 2 games only among the Switch 2's -, *Choose an image* or Ctrl+V takes one
  of yours, and *Search the web* opens an image search for the rest. It opens in a square
  that stays still while the image moves and zooms under it (*Fit whole*, *Reset*, *Crop*
  for the cover you have); saved as the server's own copy of the image, it wins over the
  catalogue's and the file's, and *Use the original* gives them back. The eShop's images
  are read through the server, from Nintendo's own hosts only. A cover chosen this way
  also stopped being swapped back for the catalogue's local copy.
- **Earlier organizes, and Undo.** The last 10 Organize runs are kept with every file they
  moved (games and their NFO/SFV/proof companions; migration `b8c9d0e1f2a5`). *Undo*, in
  *Settings > Library*, shows first what goes back and what is skipped and why, then puts
  the files back to their names and folders, newest first - never writing over a file.
- **Two or more library folders**: the Library filters by folder and sorts by it, with
  the folders' names only (never their paths), and *Statistics > Space by library* gives
  each folder its games, files, size and the free space of its disk.
- **Statistics > Space by library says what the library takes and what is left**: "2.5 TiB
  used · 3.0 TiB free" per folder, and the bar is its games against that room (games plus
  free space), leaving out whatever else is on the disk - amber below 15 % of the disk
  free, red below 5 %. It was each folder's share of the library, which read as "full",
  and then a line with the disk's own totals, which said more than anyone needs.
- **The console firmware field opens the full keyboard on a phone**: the numeric pad
  some phones show for decimals has no dot, so "23.0.1" couldn't be typed.
- **The Filters button turns the style's accent when a filter is set** (the orange dot
  is gone), and the game page says **Switch** or **Switch 2**.
- **Settings > Library, reorganized**: one topic after another (paths, watching, what the
  web shows, duplicates, verification, compression, organizer, earlier organizes), each
  with its sub-heading and line of explanation, in the same flat look as the other
  sections - no boxes inside boxes. The options a switch turns on hang under it on an
  indented line (the watcher's interval too), dimmed and locked while it is off, and
  *Save* stays at the bottom of the window while the section is on screen (above the
  bottom bar on a phone) instead of waiting after everything.
- **New screenshots** in the README and on Docker Hub (library, game page, dashboard,
  stats, files, sagas, settings, light theme and a phone), taken from this version; the
  Docker Hub page shows them from GitHub, since it can't serve images of its own.
- Local working notes (assistant guides and workspaces, logs, `.env`) are kept out of the
  repository by `.gitignore`.

## [6.2.5.57]

- Small tidy-ups in the docs, code comments and the *Clean names* help text, in every
  language.

## [6.2.5.56]

- **Game page, third round:**
  - **A marked fact keeps its title plain.** *Firmware needed* (console too old) and
    *Latest version* (an update waiting) color their frame and value only; the title
    stays as plain as *Your version* or *Size*. And each wears its own color: the
    firmware's violet, the update's amber - the two used to share the violet.
  - **A DLC's card puts its art on top**, across the window (it was a small thumbnail
    beside the text), with the name and its badge, the facts as small tiles and the
    description underneath.
  - **No more Japanese taglines over a Spanish description.** The regional TitleDB file
    carries Nintendo's text as Nintendo left it, and some games kept their short intro
    in Japanese. A store text written mostly in Japanese, Chinese or Korean is left out
    when TitleDB's language is none of those - on the game page, the Library's views and
    a DLC's card alike.
- **The verification marks are a choice.** *Settings > Library > Show the verification
  marks* sets the default (on); each user can show or hide them for themselves in *My
  account* (a new `user.show_verification`, migration `a7b8c9d0e1f3`). Rendered on
  `<html data-verification>`, so every mark - game page, Files dialog, List view - hides
  at once.
- **Sagas show every game**: every cover, a little bigger,
  in as many rows as they take - no "+N", and nothing cut mid-card when the window
  narrows.
- **One pager everywhere**: "Showing 1–24 of 42" on the
  left, the pages in the middle, "Per page" on the right, each page remembering its own
  choice in the browser - the Library (top and bottom, with the sizes that fill whole
  rows), Sagas, Files > All files, Compress and Combine, the users in Settings and Saves.
  On a phone the pages take their own row.
- **Saves, redesigned.** One row a game: its icon, name and totals fixed on the left,
  its backups as blocks in a strip to the right - the newest first and marked -
  scrolling sideways when they don't fit (a server keeping every backup made a column
  that never ended). A block downloads its backup; its bin shows on hover or focus,
  always on a touch screen. The games go by pages.

- **Files, third round:**
  - **Select all rides the pages row.** On Compress and Combine, *Select all* sits at
    the left of the pager, on the same line, instead of a row of its own.
  - **The action bar is one of the web's cards**: the selection's summary and its note
    on the left, the buttons on the right, the style's accent on its edge, and room
    between it and the pages above (it used to sit flush under them).
  - **A tab reloads only when the files changed.** The server publishes a signature of
    the files table on the realtime feed; when it moves (a task, a scan, another
    page), the tiles and the open tab follow and every other tab asks again the next
    time it is entered - only then. A record cleaned in Duplicates no longer lingers
    in All files until a page reload, and entering a tab whose files didn't move shows
    its rows at once, without asking the server.
- **Compressing with the originals kept: the output is the new file.** With *Delete
  the originals* off, the NSP used to hand its record to the NSZ and come back as a
  new file, identified and verified all over again. Now the original keeps its record
  as it was, and the file that came out (NSZ/XCZ when compressing, NSP/XCI when
  decompressing) is added as the new one, identified and verified. With the originals
  deleted the record still follows the output, and is verified again instead of
  carrying the original's verdict.
- **NUP files, read more carefully:**
  - **Metadata types counted from 0, second rule.** A build of the format's packer
    numbered them one below; a block with a type 0 was already read one up. A DLC's
    block has no NPDM to tell it: a record 0x0007 that isn't the 32 bytes of a build
    ID does (it is the source dump's name). Such a DLC showed its publisher as its name.
    It is read right and only told - the file is never rewritten.
  - **Check the files looks at the metadata no hash covers**: a build ID that isn't 32
    bytes, text that isn't UTF-8, names or icons by language that run past their
    record - reported as damage with the package and the record.
  - **Hostile tables of contents are refused** before anything walks them: names over
    0x300 bytes or paths over 0x400 (more than the console takes), folders sharing
    their children, and packages sharing their folders so many times a walk would take
    hours.
  - **A game rebuilt with its update in it** (hacBrewPackLZ) carries the update's
    version as its own: it counts as up to date instead of showing an update available.
  - **An update in a NUP never makes an update NSP obsolete.** Outdated updates (the
    list and the cleanup) compare only files that install; the newest update held only
    by a NUP used to put the NSP of the one before on the list to delete.

- **Files, second round:**
  - **No more half-broken page after an update.** The service worker used to answer
    CSS and JS from its cache while the page itself came fresh from the network - so
    after every update the fresh page wore the old styles "for a while", misaligned,
    until it settled. Static assets come from the network first now; the cache answers
    only when the server can't be reached (the offline story keeps working).
  - **Pending is live.** Entering the tab shows what runs right now (its rows used to
    sit cached until a page reload), and the list follows work as it appears or ends:
    a combine queued elsewhere shows up on its own, a finished one leaves, and the
    tile's count had already been re-asking itself every 12 s.
  - **The follow-up notice opens Pending right here**: "N tasks queued. See them on
    Pending" links to this page's own Pending tab (it used to leave for the Tasks
    page).
- **Game page, second round:** the Updates and DLC rows wear their type colors on
  their glyphs (the sections' title icons keep the web's own accent - design, not
  content), and the *Latest version* fact turns the update's amber when the owned one
  is behind it - the same treatment the firmware fact gives its violet. In the
  Library's List view the *Latest version* pill is back (green or amber, reading both
  version names); the state icon beside it was the part that went.
- **Library and game page touches:**
  - **The console filter is one stadium bar**: the options sit inside it, the chosen
    one filled with the style's accent with its count as a nested pill - in the same
    place it always was.
  - **The List view is hidden on phones** - a remembered list becomes cards there.
  - **The List view's titles** carry both version names ("3.0.0 · v1048576", plain
    text - the green "up to date" pill went), show no date after "Latest version",
    and their up-to-date/update mark says what it is on hover; its rows say "En la
    biblioteca" with the check in its circle, like the game page's own badge. Every
    update row in the sections reads both names too.
  - **Updates read both names** on the game page as well, and every row gets a
    release-notes icon - only the icon, opening a web search in its own tab - just
    after the download arrow.
  - **A DLC's name opens its own card**: the game's art beside its facts (id with a
    copy button, release date, size) and its description. The row keeps the size once,
    in a pill like the List view's, and its id gets a copy button beside it.
  - **One date format for updates and DLC**: DD/MM/YYYY, whether titledb shipped
    YYYYMMDD or the row carried a dashed ISO date (those used to show raw).
- **Statistics' charts keep one palette, the same in every style.** A donut or a share
  bar used to start from the style's accent (cyan in ownfoil, red in neon); a plain
  share is the info blue now, and the per-type rows wear the type colors - base coral,
  update amber, DLC cyan - like every other view of the same thing. The format donut
  keeps to itself: one hue in steps (info blue toward the track color), never a
  content-type color, so NSP's blue doesn't read as "update" or NUP's as "DLC".
- **Files:**
  - **Synchronize** replaces the header's refresh icon: a
    labeled button that downloads the latest TitleDB and analyzes the library again (the
    scan runs behind the TitleDB task, so new files are identified against the freshest
    names), spinning while it works and toasting its outcome. A finished task leaves the
    queue - gone means done, which the toast now says instead of crying failure. The old
    icon only re-read the database.
  - **Duplicates' tile counts each file once.** A multi-content file sits beside the
    game's base, its update and each of its DLC, and the "to free" figure summed it once
    per group (a 1.7 GiB bundle read as 10 GiB). Deleting it frees its size a single
    time, which is what the tile says now - the bulk-delete path already worked this way.
  - **Compressing with "delete the originals" off registers the original right away** -
    and the drawer's Compress follows that setting now too (it always deleted). The .nsz
    takes the row and the kept .nsp comes back as a file of its own through the normal
    pipeline, not whenever the next scan happens to run.
  - **Pending folds a game into one row - and counts what it shows.** Compressing or
    combining a whole game listed its base, update and DLC each with a bar of its own;
    one row carries the game now, its bar the mean of its files' tasks (or the game's
    own combine task). The tile and the pager count the same processes, not files (a
    six-file combine is 1 pending, not 6), and the tile re-asks the count on its own -
    work queued elsewhere used to need a page reload to show up.
  - **Compress and Combine filter like All files**: no more rows of "All / Uncompressed
    / Compressed" pills above the list - the toolbar keeps the search, then the chips
    and the "+" that adds a filter, the same as the flat list.
- **One color per content type, in every style.** What a file holds no longer follows the
  style's accent: a base game is coral (a new `--op-base`, its own red apart from the one
  of errors), an update amber, DLC cyan, a Multi gold and firmware violet - the same in
  light and dark, ownfoil, neon or joycon, in badges, tiles, chips, tables and dialogs.
  What used to drift with the style and now doesn't: the game page's missing-DLC badge,
  the Library's *Games* and *DLC missing* tiles, and the Compress panel's Multi chip
  (blue before, gold like every Multi now; Base went coral and stopped colliding with
  DLC's cyan in ownfoil and joycon). And the types are identified by their color in more
  places: the Files table's Content column shows each type as a colored chip (a
  multi-content file leads with the gold Multi one), the game's file dialog tints each
  row's icon, and the List view's Base game / Updates / DLC sections carry their dot.
- **Library**: no count beside the title (the *Games* tile says it); the search lasts while
  you stay on the page - views and filters keep it - and starts empty when you come back
  from another page (it was remembered for good; the filters still are, and Ctrl+K's
  search still fills it); the List view's updates show no date.
- **Sagas**: a complete saga is framed in gold with a trophy before its "10 of 10"; pages
  of 24 cards, in one, two or three columns - each divides 24, so only the last page can
  end with a short row. The covers' row is capped to the card (it used to run past the
  edge on narrow windows), and hovering a card lifts and marks it like a game's - the
  trophy and the count stay gold, the frame joins the hover like any other card.

- **A big library stays responsive while it scans.** SQLite takes one writer at a time,
  and a scan made thousands of tiny writes the web and the workers queued behind:
  - **Batches**: a scan commits its new files 200 at a time and queues their tasks in one
    transaction; the library pass, the verify pass and the artwork do the same. Measured
    on 3,000 files: the scan went from 18.3 s to 1.7 s, queueing 3,000 tasks from 8.4 s
    to 0.07 s.
  - **Artwork**: only the titles still missing an image get a task (it was one per game
    and DLC, whatever their state).
  - **No passes for nothing**: an unchanged TitleDB (most runs, every 12 h and at each
    start) no longer sets off a pass over the whole library; a scan that finds nothing
    new runs none unless some file still owes a stage; a scan of every library runs one
    pass at the end instead of one per library.
  - **The live Tasks view** gets the oldest 1,000 open tasks (10,000 was read four times a
    second) and reads a long queue once a second; one line under the queue says how many
    more wait behind.
  - **Pending** hides the identify and organize stages of a file a task already has in
    hand (they flickered in and out), and the server builds at most 500 rows (`total`
    still counts all); the tile asks for the count alone.

- **Duplicates show each copy's real name**: compressing or decompressing moved a file to
  `.nsz`/`.xcz` (its path) but left its name and folder as they were, so Duplicates listed
  `game.nsp` twice while the file panel said `.nsz`. Both follow the path now, and every
  start repairs the rows left behind.
- **Files > Compress and Combine go by pages of 100 games**, with the range and arrows
  above and below the list (another search or filter starts at the first page). A game's
  name opens the file panel on the right, as in the other views, instead of leaving for
  the game page - the panel now sits beside these lists too.
- **Files > Pending: a progress bar per file**, from the task working on it: its share
  while it runs, striped while it waits in the queue, empty before a task has it. It
  updates every 2 seconds; the files whose task finished leave the list, which is asked
  again at most every 15 s (during a big scan a task ends every second, and the list is
  the page's heaviest request).
- **Pending also lists Files > Compress and Combine work**: a file queued to compress,
  decompress or split, and every file of a game being combined, with the operation as its
  stage and the same progress bar (a combine's bar follows its game).

## [6.2.5.55]

- **The Tasks cards keep their size**: each list sits in a frame of a fixed height - 10
  rows for Queue and Failed, 5 for Scheduled and History - and scrolls past it. The
  frames used to be sized from the rows, so the cards grew and shrank every time a task
  came or went.
- **The whole queue is shown**: the note "Showing the 200 oldest tasks" is gone, with the
  cap behind it (a safety limit of 10,000 stays). Rows are diffed, not redrawn, so a long
  queue costs little.
- **A scrollbar that fits the cards** in those lists, and in the Stats and Dashboard
  lists too: thin, rounded, in the border color, with room between it and the text.
- **The Stats and Dashboard cards keep their size** as well: a list's frame holds its 10
  (or 4) rows' height with fewer rows, empty included, measured from the rows as they
  render (a `--row-pitch` until there is one).
- **The Files tiles are the Library's**: an icon in the tile's color, the count, the label
  and a note, two rows of four; the one in use is outlined in **its own color** with a
  check (it took the accent color, whatever the tile), and a clean tile shows a green
  check in its icon. New order: every file, unidentified, compress, combine, then the
  rest as before.
- **"Bundle" is now "Multi"** (*Paquete* in Spanish read like a repack, a different
  thing): the same box icon and counts, `Multi 1G+1U`, on the game page, the cards and in
  Files.
- **What a Multi file holds is listed where it belongs**: its update and DLC show in the
  game page's Updates and DLC and in the List view as *In the library* with a **Multi**
  chip - no size and no download of their own, since they come in one file. That file is
  downloaded from the Files dialog or the base game's row.
- **Credits**: [NXPress](https://github.com/DeLFuS77/NXPress) (NSZ/XCZ compression) and
  [NUP](https://github.com/a55uka/nup) (the NUP format) in NOTICE.md and the README.
- **Library Cards view on a phone: one game a row** (two from 576px). Two side by side
  cut the title short and broke the id over two lines; the Compact view keeps two.

## [6.2.5.54]

- **`{packageContents}` is counted: `1G+1U+5D`**, as file names have always said it (it
  read `Base + Update + DLC`, which surprised a template written for counts). The names
  moved to the new `{packageNames}`; `{packageCounts}` stays, the same as
  `{packageContents}`. A template already saved with `{packageContents}` renames its
  bundles on the next organize.
- **Who gets what by email**: of the events turned on in Settings, a user gets games
  added, new updates and DLC, and **their own** save backups (not other people's); corrupt
  files and failed tasks go only to admins and collaborators, who also get every backup.
  `notify()` takes the user a backup belongs to.
- **The language menu leaves the top bar for signed-in users**: it is in My account
  (*Web language*). Visitors who aren't signed in keep it in the bar.
- Shorter texts in My account for the language and the email news. **On a wide window
  its two big cards (profile picture, save vault) each have two cards beside them** -
  console and library, email and password - that share the big card's height between
  them, instead of rows where a short card left a gap next to a tall one.
- **A template with an unknown field is refused on save**, naming it. A field the server
  didn't know (`{packageNames}` on 6.2.5.53) made the organizer skip every file without a
  word, so a changed template renamed nothing.
- **Sorting by size puts both consoles together**: the size is the bytes of the files
  the library holds (the catalogue's figure only for games you don't have). The
  catalogue's own size is missing or written differently for Switch 2 games, which sorted
  them apart from the rest under *All*.
- **The Library tile in use is marked** - outlined in its color, with a check; *Games*
  too when nothing narrows the list - and a second click goes back to every game. On
  hover a tile lifts gently, eased in and out (it used to jump), and not at all for
  people who ask their system for less motion.
- **Faster web uploads on a fast network**: chunks start at 8 MiB and double while each
  goes up in under 1.5 s, to 64 MiB - each chunk waits for the server's answer before the
  next, so on a gigabit LAN small chunks spent more time waiting than sending. A proxy's
  413 still halves them, and caps them from then on. The server reads them in 4 MiB
  blocks. Install.md: `client_max_body_size 64m;`, and the local address for LAN uploads.
- **The list dialogs of Settings (users, paths, backups) are wider**, so the users table
  fits whole in a full window; it still scrolls in a narrow one.
- **Settings > Templates**: the fields listed compactly, one per line in two columns.
- **Settings > Notifications: the channel cards start folded**, each showing its name,
  icon and *Enabled* switch, in the same two columns; a click on the name opens its
  fields. Eight cards open at once made a long page to scroll past for the one or two
  channels in use. Two cards side by side keep one height when both are open (a short one
  no longer ends halfway down its neighbour).
- **The message language belongs to the channels**: *Channel language* sits by the
  *Channels* heading and says what it covers - Discord, Telegram, the Email card... Each
  user's own emails go in the language of their profile, as before. A shorter
  introduction to the section.
- **Settings > Workers in two columns**: the I/O limit, with its long help, on the right.

## [6.2.5.53]

- **New template fields** in every organizer template: `{packageContents}` (`Base`,
  `Base + Update`, `Base + Update + DLC`...), `{packageCounts}` (`1G+1U+5D`, games first)
  and `{sizeGb}` / `{sizeMb}`, so a bundle can be named `Nintendo Switch 2 Welcome Tour
  [Base + Update] [3.23 GB].nup` or `... [1G+1U+5D].nsp` - with the file's own extension.
  Settings' template help lists them, with an example.
- **A bundle says so**, as a gold *Bundle 1G+1U+5D* badge among a card's badges (cards
  and compact covers) and in the game page's header - not as text on the cover, which it
  crowded. A cover's badges now stack one under the other, clear of the star, always in
  the same order: firmware, base game missing, bundle. GraphQL's `downloadableFile` gains `contents` (one BASE / UPDATE / DLC entry
  per content) for a file holding several.
- **A NUP's game without an id is kept.** Some Switch 2 NUPs store the game's package
  without its title id (a dump without its NPDM): it was skipped, and the file listed as
  "Update + DLC" although the game runs. It takes the program id its update (or DLC)
  carries.
- **More notification channels: Gotify, Pushover, Slack and email.** Every channel in
  Settings > Notifications is a card of the same shape - icon, name and switch on one
  row, then its fields - instead of the previous mix. The email channel uses the server's
  SMTP (`SMTP_*`) and sends an HTML email: a row per item with the game's cover (when
  TitleDB has a web address for it) and a button to the library. `notify()` takes the
  game's title id for that; the other channels are unchanged.
- **Each user can get the news by email** (My account): with notifications on in the server
  and SMTP set up, a user with a verified email turns on "Email me the server's news" and
  gets them at that address - no channel to set up in Settings for it. A user gets the
  game news (games added, new updates and DLC); an admin also gets the housekeeping
  (corrupt files, failed tasks, saves). Each email is in the user's language.
- Only users who may see the library (shop access, or admins) get the game news by email,
  and the list is read again when a user's permissions change. Slack messages escape
  `&`, `<` and `>`, so a file name like `<!channel>` can't ping the channel.
- **The language is a setting of My account**, kept on the user (the nav's language menu
  changes it too, and a user who never chose gets the one they browse in): the web and
  the emails the server sends them are in it. Migration `f6a7b8c9d0e2` adds
  `user.notify_email` and `user.language`. The email channel's addresses keep the
  messages' language, and the test message goes only to them.
- **Account emails are HTML** (`mail_html.py`): the shop's name in a header band, the
  subject as heading, the explanation, and the link as a button - spelled out below it
  for clients that block buttons - with the plain text still sent beside it. One layout,
  inline styles only (mail clients drop stylesheets), every text escaped.
- **Settings > Library > Templates reads in order**: the four templates in a 2 x 2 grid,
  then every field in a grid of name and meaning, instead of a long column beside an
  emptier one. The help showed `<code>` literally for the new fields; fixed.
- **Two copies of a NUP are duplicates** of each other. NUPs were left out of the
  comparison altogether; they're compared with NUPs now (never with an NSP or XCI of the
  same game), and a bundle's copies make one group instead of one per content.

## [6.2.5.52]

- **Bundles are organized with any template.** A file holding the base game with its
  update and DLC (an NSP, XCI or NUP bundle - every Switch 2 NUP is one) only gave the
  "multi" template `{titleName}`, `{titleId}` and `{extension}`: a template using
  `{appVersion}`, `{appId}` or `{appName}` failed (`KeyError`) and the file stayed
  unorganized, on Switch and Switch 2 alike. It now gets every field: the base game's id
  and name, and the newest version it holds (its update's). A bundle is also named after
  its base game whatever order its contents were read in.
- **An NSP holding several contents is read whole.** Identification asked nsz for the
  NSP's CNMT and got only the first one, so a combined NSP (Files > Combine) counted as
  its base game alone: listed as a duplicate of the base, named like it, never offered to
  split. Every `.cnmt.nca` is read now. A file identified before keeps its old reading
  until *Identify again* (Files drawer), which now also organizes it again - its name
  depends on what it holds.

## [6.2.5.51]

The Library reads the same in every view and gets what people asked for most: their own
favourites and more ways to sort. A new kind of user, the collaborator, looks after the
server with an admin's eyes and none of an admin's buttons. Two migrations
(`d4e5f6a7b8c0` favourites, `e5f6a7b8c9d1` collaborators), applied on start as usual.

**Library**

- **The list view takes the same filters as the cards** (ownership, updates, DLC,
  favourites) and the *All / Switch / Switch 2* pills. Its own "Complete / Incomplete /
  With errors / Repacks" filters are gone: they described files, not games.
- **One row of pills, the console one.** The second row (*All*, *Update pending*,
  *Missing DLC*, *Up to date*) repeated the Filters menu; it's gone from every view, and
  the tiles at the top still apply those filters in one click.
- **Every game says its console**: cards, compact covers and Sagas show "Switch" for
  the first console's games, as they already showed "Switch 2", next to the format.
- **The update mark on a card says "Update available"** on hover - the card's name link
  stretched over it and the tooltip showed the game's name.
- **An "Up to date" tile with its share** (*Up to date · 64%*) replaces the total size,
  which only admins could see, and the big percentage bar under the tiles. Every tile
  is a button that shows its games.
- **More ways to sort**: name, release date, region, size, date added and ID, with one
  button for each direction (the one in use lit) instead of a single toggle. Sort
  expressions are split at their own commas only, so one with a `COALESCE(a, b)` (the
  list's ID) no longer breaks the query.
- **Favourites, per user.** A star on each cover and an *Add to favourites* button on
  the game page; *Favourites only* in the Filters menu shows just your games and
  combines with the other filters. Each user keeps their own list (anonymous visitors have none). The
  GraphQL answer depends on who asks now, so its cache key carries the user's
  favourites too - a star changes the next answer instead of a stale 304.

**Collaborators**

- **A fourth permission, Collaborator** (Settings > Authentication): sees every admin
  page and changes nothing but one thing - they may **upload games** (the web upload:
  start, send, cancel). Admin routes answer them on GET only, GraphQL lets them read
  like an admin (a separate read flag: `can_admin` still means a real admin, so any
  write check fails closed) and refuses every mutation, and the pages hide or switch off what
  changes something (services, settings, deleting, cleaning, compressing, verifying,
  task cancelling, uploads), with a notice at the top. The settings they read come
  without secrets, and backups and the settings export stay with admins (they hold
  keys). Saves: like an admin, a collaborator downloads every upload from the
  Dashboard's *Uploaded saves*.
- **The Saves page is one's own, for everyone.** Admins used to see every user's
  backups there; now nobody sees anyone else's on that page (paths name only one's own
  space), and every upload is reached from the Dashboard's *Uploaded saves*.

**Files: Compress / Decompress and Combine / Split**

- **Compress / Decompress** (a new tile in Files): every game with its NSP, NSZ, XCI and
  XCZ files under its icon - base, update, DLC or bundle, each with a checkbox. Filters
  for *Uncompressed* / *Compressed* and per format, a search, and two buttons: compress
  the uncompressed ones picked, decompress the compressed ones. Each file becomes a task
  and is converted in its own folder.
- **Combine / Split** (another tile): each game whose base is a loose NSP/NSZ with its
  latest update and/or DLC as loose NSP/NSZ files, to join into one file next to the
  base (NSP, or NSZ when a part is already compressed) - and every combined file, to
  split back into one file per content. Nothing is decrypted or recompressed: NCAs,
  tickets and certificates are copied into new PFS0 files (`containers/merge.py`), the
  update's delta fragments and the loose XML metadata are left out, and every NCA is
  checked against its source (content hash) before an original goes. XCI and NUP files
  aren't offered.
- **The options are Settings'**, shown under each panel like the other Files views: the
  compression level, and a new **Delete the originals** switch (Settings > Library >
  Compression, on by default) - off, both stay and the next scan handles them as the
  duplicate settings say. The automatic compression of a scan keeps deleting as before.
- Collaborators see both panels and run neither; both need the console keys.
- **Each Files tile has a color of its own** (they were mostly the same), and a long name
  takes two lines instead of an ellipsis. Compress and Combine come right after *All
  files*.
- **Games are folded to one line** in both panels - icon, name, how many files and their
  formats - and open with the arrow (or a click on the line) to pick single files; a
  game's checkbox picks all of its own either way.

- The bar with the buttons stands out from the page (a lighter surface with an accent
  border), and the Compression panel no longer lists the automatic compression switch -
  that's a scan's, these panels are run by hand.

**My account** says who is signed in: the user name next to the profile picture, the
email, and the role (Admin, Collaborator or User) with the shop and backup permissions.

**Search (Ctrl+K)**

- **Every page and panel**: Upcoming, Sagas, Saves, My account, each Files view
  (Compress, Combine, Duplicates...), Tasks, Statistics, Services - and **Settings once**:
  its sections no longer have an entry each, their words (users, notifications...) find
  Settings.
- **Users by name or email**, for admins and collaborators: a result opens the users
  list already searched for them.

**Saves and Tasks**

- **The Saves page says what the server keeps**, in an amber notice: how many backups
  of each game (the oldest go first), and how many different games each user may keep
  saves of, with how many they already use (Settings > Save vault).
- **Tasks: Queue and Failed are independent.** The page got one window of 200 tasks
  for both, oldest first, so a long list of failures crowded the queue down to one row
  until Failed was cleared. Each now gets a window of its own.

**Releases**

- Release notes are short and plain from now on, and credits to other projects live in
  `NOTICE.md` and the README's credits, not in the changelog.
