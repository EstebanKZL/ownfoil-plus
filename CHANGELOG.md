# Changelog

All notable changes to Ownfoil-Plus are documented here, version by version. This
only covers this fork's own changes on top of [Ownfoil](https://github.com/a1ex4/ownfoil) -
see the upstream project for its own history.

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

## [6.2.5.50]

A round on what the library knows and how it reads it - more update sources, every DLC of
the catalogue, firmware read from the files themselves, NUP files - plus a pass of polish
over the Library, the game page, Statistics, Settings and Services, nine more interface
languages, and a round of security fixes. One migration
(`c3d4e5f6a7b9`), applied on start as usual.

**What the library knows**

- **Update versions from more sources.** The TitleDB release is built from
  blawar/titledb, which can go weeks without changes while new updates come out.
  borntohonk/titledb's `versions.json` and 16BitWonder's nx-versions (with its changelog
  for the dates) now add the versions it lacks, each downloaded only when it changed and
  checked before it's trusted; a source that fails keeps its last good copy
  (`titledb/extra_versions.py`).
- **Every DLC of the catalogue.** `cnmts.json` only lists the DLC someone dumped:
  Biomutant's nine language packs were missing, so the game read as complete. A game's
  DLC are now every catalogue entry under its title ID (game id + 0x1000 + index), with
  `cnmts.json` adding what it knows. The first pass with this doesn't announce old DLC as
  new.
- **A file whose contents can't be read is identified by its name** (`[TitleID][vVersion]`)
  instead of staying unidentified - a missing master key no longer hides a game.
- **A DLC with a newer version is a pending update, not a missing DLC.**
- **The firmware an update needs, read from its own file.** TitleDB has no
  `requiredSystemVersion` for many older updates (Animal Crossing's up to v1245184, for
  instance), so their row on the game page said nothing. Each base game's and update's
  CNMT carries it: it's now read on identification and stored
  (`apps.required_system_version`), and used whenever TitleDB has none. Files identified
  before are read once, in the background, when keys are loaded. Updates you don't have
  still depend on TitleDB.

**NUP files**

- **`.nup` files are read without keys** (`containers/nup.py`, format version 1 of
  a55uka/nup): one file holding a decrypted game, its updates and its DLC, identified
  from its table of contents (whose SHA-256 is checked first) and shown as one
  multi-content file. Verification checks every file inside against its SHA-256 (the
  "signature" level is the table of contents' own hash), no keys needed. They can be
  uploaded and are organized as one file.
- **Never offered to consoles**: Tinfoil, Sphaira and CyberFoil can't install them, so
  the shops list only NSP, NSZ, XCI and XCZ; the web library keeps them.
- **Never a duplicate**: a NUP and an NSP/XCI of the same game are different things to
  keep, so NUP files stay out of the duplicate groups, the dashboard's duplicate alert
  and the outdated-update cleanup.

**Organize**

- **NFO, SFV and proof files go with their game.** A file named as the game
  (`game.nfo` next to `game.nsp`) takes its new name; a release folder left holding only
  notes, checksums, images and a `Proof` folder hands them over, so it ends up empty. A
  name already taken stays where it is. On by default, `Take NFO, SFV and proof files
  along` in the organizer settings.

**Library**

- **The counts say the same thing everywhere.** "Pending updates" added the DLC with a
  newer version to the games (54 = 50 games + 4 DLC) while the progress bar counted games
  only: the tile now counts games ("of N games"), the same figure the "up to date" share
  comes from. The "Games" tile is clickable and shows everything, with the `All` pill lit.
- **Wording**: "DLC faltantes" for the tile and "Faltan DLC" for the pill and badge.
- **One color per meaning, two new ones**: DLC counts in cyan (`--op-dlc`) on cards and in
  the compact view; "needs firmware X" in violet (`--op-firmware`), as is the game page's
  firmware box and an update the console is too old for.
- **Cards** show the file format, a pending-update mark and "DLC 1/2"; the icon view is
  now a Compact view; opening a game and coming back shows the whole library again.

**Game page**

- **Files** replaces *Download all* and the file list at the bottom: a dialog with every
  file you may download (its name for admins, what it holds for everyone else, every part
  of a NUP or multi-content file), each with its size, verification and its own download,
  and *Download all* at its foot. Downloads are the browser's own.
- More room under the section titles (Screenshots, Updates...), which a global heading
  reset had swallowed.

**Statistics**

- The lists' scrollbars sit at each card's right edge, as in *Latest downloads*; *By user*
  and *By client* show four rows, the rest a scroll away.
- **Duplicate files left Statistics**: they're resolved under Files (its Duplicates tab),
  which already had everything this widget did.
- **The download history is kept for good.** It was pruned after a year; only *Clear*
  empties it now.

**Settings, Services and the rest**

- **Users** (Settings > Authentication): a cleaner list - picture, name and email, a
  column per permission, edit and delete - ten per page, with a search by name or email.
  A new user starts with Shop and Backup checked and Admin unchecked.
- **Services** gains two cards: *Public shop* (consoles without a user and password) and
  *File watcher*. LAN discovery keeps its card; its explanation and the Docker/Windows
  warning moved to a new **Server network** section in Settings, with its switch.
- **Dashboard**: the "Status" chips are gone - each service's state is in Services.
- **Saves**: the list of library games without a backup is gone; the page lists backups.
- **My account**: *Save* sits at the top right of the profile picture section.
- **Top bar**: on narrow screens the search button no longer touches the menu button.
- **Upload**: each destination library shows the free space of its disk.

**Security**

- A library file that is - or links to - something in the config folder (keys, session
  key, database, backups) is never served for download, by any route.
- An unfinished upload belongs to the user who started it: nobody else can add to it,
  read it or cancel it.
- A saved ntfy token is not sent to another server when only the address changes: it has
  to be written again. (SMTP and Google secrets live in the environment, never in the
  settings.)
- Sign-in redirects already refused `//host` and `/\host`.

**A second pass**

- **Library tiles**: just the figure under "Pending updates" and "Missing DLC" (the "of N
  games" / "in N games" notes are gone), and "Total size" opens Statistics.
- **Back from a game, the Library is as you left it**: the same page of the grid, filters,
  search and scroll. (It used to start over on page 1 with everything showing.)
- **DLC "35 / 32"**: the game page counted only the catalogue's DLC, while the card also
  counts the ones you have that the catalogue doesn't list. Both count the same set now,
  and those DLC show in the list too.
- **My account**: *Save* is in the page header (under the title on phones).
- **Save vault: who may use it** - two new checkboxes, admins and users who aren't admins
  (with the Backup permission), both on by default. They decide who JKSV lets in, who sees
  the Saves page and the vault in My account.
- **Tasks**: Queue and Failed show ten rows and scroll the rest, counting every row - a
  scan with hundreds of files under it showed them all, since only top-level rows counted.
  "Interrupted by application restart" now shows in the page language.
- **Settings stays short**: users, library paths, backups and the artwork disk usage open
  in their own dialog from a "View ... (n)" button beside the section's other buttons;
  editing or deleting from a list comes back to it.
- **Firmware of older updates**: checked against the raw TitleDB data - its `cnmts.json`
  has no `requiredSystemVersion` for many older updates (all of Dragon Ball FighterZ's
  before v983040), so for updates you don't have there is nothing to show; the ones you
  have are read from the file.

**A third pass**

- **"Up to date" means nothing missing**: the Library's "Games up to date" bar and its
  "Up to date" pill counted games with the latest update even when they lacked DLC; they
  now need the latest update *and* every DLC (new `stats.currentTitles`). "Pending
  updates" still counts updates only.
- **Settings > Library has one Save**: the file watcher's own button is gone, the
  section's Save stores it too.
- **Sign-up is offered whenever registration is open.** The link vanished when neither
  email nor Google was set up; now the sign-up page says what an admin has to set up.
  Every account made there still verifies its email (by link, or Google's verified
  address); only an account an admin creates may have an unverified one.
- **Sagas without borrowed crossovers**: Wikidata files crossovers under every series
  they borrow from (Persona 5 Strikers and Fire Emblem Warriors under Dynasty Warriors).
  When a game's name carries the whole name of some of its series, it stays in those.
- **The same game once per saga**: a game the catalogue lists twice, from another region
  or edition under the same name ("Skyrim" and "Skyrim®"), counts once - the copy you
  have wins - so it no longer shows as missing.
- **The Sagas page**: a search, "To complete" / "Complete" tabs with their counts, and a
  card per saga with its cover, "4 of 6", a striped bar, every game out so far (the
  missing ones greyed, each opening its page) and "View the saga".

**A fourth pass**

- **Every new account gets the shop and save backups** - signed up with the form, with
  Google or made by an admin (who can still untick them); never the administration.
- **The Dashboard's lists**: the latest downloads (moved from Statistics, in the same
  look - file, size, address, user and client chips); the new **Uploaded saves** - every user's save backups, each with a download button for
  the admin (`/api/admin/saves/download`) - and **Recently added** in that same look.
  Each shows ten rows and scrolls the rest.
- **Save vault**: 2 backups per game can be kept now (2 / 5 / 10 / 20 / 50 / All), and a
  new **Games with saves per user** limit (10-50 / All). It counts different games, not
  their copies: at the limit, saves of a new game are refused (WebDAV 507) until the
  user deletes every save of another one, which also drops that game from Saves; nothing
  is ever deleted to make room.
- **Settings dialogs**: the paths, disk usage and backups tables share the users list's
  look (framed block, small uppercase headers, icon buttons).

**A fifth pass**

- **One search bar**: Sagas, Upcoming releases and now **Saves** (by game, and for an
  admin by whose) share the same full-width search bar.
- **Saga cards keep one size**: one row of covers (the rest as "+N"), cards of a row as
  tall as each other, "View the saga" at the bottom - a saga with many games no longer
  stretches its card.
- **No sub-saga twice**: a series whose every game is already in a bigger saga
  (Pokémon Legends in the Pokémon main series, Minecraft: Story Mode in Minecraft) isn't
  listed apart.
- **A saga's bar** spans its whole card.
- **Statistics**: the note under the downloads is gone.

**A sixth pass**

- **Nintendo Switch 2 games** (TitleDB lists them, with title ids starting 04): a
  "Switch 2" mark on their cards (Library, Sagas, Upcoming), a **Both / Switch / Switch 2**
  selector with counts above the Library's pills (`apps(console:)` in GraphQL), and the
  setting **I have a Nintendo Switch 2** (Settings > Library, off by default): off, the
  Switch 2 games you don't have stay out of Sagas and Upcoming releases; the ones you
  have always show.
- **Sagas take the games named after them**: Wikidata links "Football Manager Touch 2018"
  to Football Manager but not "Football Manager 2019 Touch"; a game with no series of
  its own now joins the series of two words or more its name starts with (one-word
  series like "Mario" never take games by name).
- **Sagas: an "All" tab**, first and the default, beside "To complete" and "Complete".
- **Save vault**: a line under "Backups kept per game", and a shorter one under the games
  limit.

**A seventh pass**

- **Sagas leave out Cloud versions and demos** ("Resident Evil Village Cloud", "... Online
  Tournament Demo", "Pre-launch" events) - they aren't games of their own.
- **Dashboard order**: Recently added across the whole width; below, Uploaded saves and
  the latest downloads.
- **Card sizes are fixed**: the Cards view shows at most four a row (two on a phone,
  three on a tablet) and the Compact view one size; the size slider is gone.
- **Page sizes fill whole rows**: Vista offers 10 to 100 - each rounded to whole rows of
  the cards the window shows now (12, 20, 32 ... with four a row) - instead of fixed
  values and a custom field, and follows when the window is resized, so the last row is
  never left with one card. The List view takes 10, 20 ... 100.
- **Upcoming releases: "Just released"**: the games out in the last 30 days, newest
  first, in one row that scrolls sideways, each with its day over the cover. Upcoming
  releases now always shows Nintendo Switch and Switch 2 games (the latter marked);
  "I have a Nintendo Switch 2" only concerns Sagas.
- **A cleaner Filters menu**: titled groups (Ownership, Updates, DLC; Files in the List
  view) of chips, and "Clear filters" at its top.

**Languages**

- **The web UI in 11 languages**: to English and Spanish it adds French, German,
  Italian, Portuguese (Brazil), Dutch, Russian, Japanese, Korean and Simplified Chinese,
  each listed by its own name. The new ones live in `app/locales/<code>.json`, merged
  into the same `t()` at start; a missing string falls back to English, and a test
  checks every file keeps the English keys, `{placeholders}` and HTML tags. They are
  machine translations, worth a native speaker's review.
- **Automatic (browser language)** is the new default: without a choice, the page
  follows the browser's `Accept-Language` (`pt-BR` → Portuguese, an unknown one →
  English), and `<html lang>` says which. Notifications can be sent in any of them.

**Docs**

- Install.md has a step-by-step guide for public registration: the public address, SMTP
  with Gmail, Outlook and other providers, and Google sign-in in the Google Cloud console.
  README links it, and DOCKERHUB.md was rewritten with every feature, the environment
  variables, volumes and ports, and the same quick setup.

## [6.2.5.49]

A round of improvements: polish on the admin pages, things for each user (their console,
the games to come, their saves, their picture), accounts people make themselves, a
tidier Library and one place to switch the server's services on and off. The database
gains four migrations (up to `b2c3d4e5f6a8`), applied on start as usual.

**Admin pages**

- **Section titles had no room above them.** A global `margin: 0 !important` on
  headings won over every page's spacing; section titles get their own now.
- **Clean DB in the Files drawer**: a file that no longer exists on disk can be dropped
  from the database from its own row, without waiting for a library scan.
- **Tasks reads in pairs**: Queue next to Failed, Scheduled next to History, each list
  capped (10, 10, 5, 5) with the rest a scroll away - a long queue no longer pushes
  the failures off the screen.
- **Statistics lists look like the Dashboard's**: rows with each game's icon instead
  of plain tables, from one shared helper (`static/js/title-list.js`).
- **Downloads in Statistics match the rest of the page**: the section's own title, the
  page's stat tiles, and a card per list - the most downloaded with their place and a
  share bar, users with their picture, clients with their icon, the latest downloads
  with user and client chips. With "last 365 days" the per-day chart drew bars wider
  than the page, pushing it sideways and hiding the days with downloads; it fits now.
- **Services is a control panel** (`/admin/services`): each service - user
  registration, the store, maintenance and backups, notifications, the save vault, LAN
  discovery - with its state, a switch that applies at once, and a link to its
  settings. The store's switch is new: off, Tinfoil, Sphaira and CyberFoil are told the
  shop is closed (in each one's own format, which they show), while the web library
  keeps working.

**For each user**

- **My account** (`/account`, the person icon): your console's firmware, so games and
  updates that need a newer one are marked in the Library and on their pages
  (`requiredFirmware` in GraphQL, from TitleDB), and whether the List view shows
  background images for you. Admins kept the only say on both before.
- **Upcoming releases** (`/upcoming`): the games still to come by month, a wishlist per
  user, and "For you" - your wishlist plus the next games of sagas you own.
- **Sagas** (`/sagas`): the series you own games of, as "4 of 6", with what you're
  missing and what's coming. TitleDB has no series, so they come from Wikidata
  (including names only given in its language-neutral "mul" labels, like Mario Kart),
  at most once a week after a TitleDB refresh, kept in `data/series.json`.
- **A save vault for JKSV**: the console's save manager can upload its backups over
  WebDAV at `/dav/`. Each user (with the Backup permission, or an admin) has their own
  space and their own vault password - set in My account, hashed, never the web
  password - and downloads their own `webdav.json` there; nobody reaches another's
  backups, from the console or the web. An admin turns it on for everyone (Services)
  and sets how many backups each game keeps; each new one can be notified, with whose
  it is. It only takes ZIP backups inside the JKSV folder; it reads a ZIP's directory
  itself to refuse archives that would unpack to far more than they weigh, a cut-off
  upload never replaces a good backup, and wrong passwords are locked out like the web
  login. The new **Saves** page lists one's backups by game, to download or delete;
  admins see everyone's, each card saying whose.
- **A profile picture** (My account): one of a gallery of twelve avatars drawn for this
  project, or an uploaded image - opened with Pillow, cropped square, shrunk to 256 px
  and saved again as JPEG under a random name, so what is served is always the
  server's own copy. It shows in the top bar and in the users table.
- **One card per game in the Library's Cards view**: no more DLC cards or DLC/update
  badges - a game's page lists those. A game you own only DLC or an update of shows
  through its base game, in grayscale with "Base game missing", and its page says what
  you have and that the base game is needed. The game page's DLC rows open their
  catalogue description, with date and size. Cards and Icons each remember their own
  size; the page size stays one for every view.

**Accounts people make themselves** (off by default: Settings > User registration)

- **Sign up** with a user name, email and password; the account works once its email
  is verified. **Sign in with Google** makes or signs into an account with a verified
  Google email. **Forgot your password?** sends a one-hour, single-use link. New
  accounts get shop access only - never the administration or the saves. Existing
  accounts can add an email and set or change their password in My account.
- Email and Google are set with environment variables (`SMTP_*`, `GOOGLE_*`), never in
  `settings.yaml`, so their secrets stay out of backups and exports; `SECRET_KEY` is
  accepted as an alias of `OWNFOIL_SECRET_KEY`.
- **Built not to be abused**, after a security review:
  - links in emails use only the public address set in Settings, never the Host of the
    request - anyone can forge that to have a reset link point at their own server.
    Without the address, account emails are off;
  - a verification link works once and doesn't sign in (mail scanners open links);
  - an email nobody verified is only a claim: it blocks no one from signing up with
    it, and Google never links to it;
  - nothing tells whether an email has an account: signing up with a taken one
    answers the same (and warns its owner), and emails go out in the background so
    the page's timing doesn't tell either;
  - tries are limited per network address, per email and per user; wrong current
    passwords in My account lock that form like the login.
- The migration adds the columns in place instead of rebuilding the `user` table,
  which with foreign keys on would have cascaded into the wishlist.

## [6.2.5.48]

- **The weekly image rebuild no longer publishes unreleased work.** Every Monday the
  Docker workflow rebuilds `latest` to pick up Alpine and Python security patches - but
  it built whatever was on `main`, so anything merged and not yet released went out as
  `latest` without a version. It now rebuilds the newest version tag (and runs the tests
  on that same code); a release still publishes its own tag and `latest` as before. A
  manual run of the workflow does the same as the schedule.

## [6.2.5.47]

Housekeeping after the redesign: what it left behind, and the name where people see it.

- **The Ownfoil-Plus name everywhere it shows.** The Statistics page still said
  "files *ownfoil* could not match"; the Helm chart was still called `ownfoil` and
  pointed at the upstream repository, and its install command used `Ownfoil-Plus` as
  the release name - which Helm rejects, release names are lowercase - so it's
  `ownfoil-plus` now. The Compose service, the dev container and the container's start
  message say Ownfoil-Plus too. Names that existing installs depend on stay as they
  were: the `OWNFOIL_*` variables, `ownfoil.db` and the backup file names, the
  `ownfoil_*` Prometheus metrics, the LAN discovery handshake Sphaira answers to, the
  style id saved in settings and the `ownfoil` command.
- **A broken link fixed**: `Install.md` sent "First steps" to `Usage.md#using-ownfoil`,
  a heading that had become "Using Ownfoil-Plus". A test now checks every link into
  `Usage.md`.
- **Dead code out**: the styles of the old Library card overlay and of the old details
  modal (replaced by the game page), a leftover Files suggestion menu, and 24
  translations nothing used anymore. Tests now fail if a style or a translation is left
  unused like that again.
- **The redesign's planning notes** (`docs/superpowers/`) are no longer shipped; they
  stay in the git history, and the changelog explains each stage.
- The branches of merged pull requests were deleted from GitHub; `main` and Dependabot's
  open ones remain.

## [6.2.5.46]

A new design for the web UI, built in five stages (credits in the new `NOTICE.md`).
Every page now looks like
one product instead of each page carrying its own colors, and every big page's
JavaScript moved out of its template into `static/js/`. Nothing a setting does changed;
no server, route or database changes beyond what each stage notes.

Stage 1 lays the foundation the next ones build on:

- **Design tokens.** Every color now lives in one file, `static/css/tokens.css`, which
  also feeds Bootstrap's variables: existing pages take the new look without being
  rewritten. Each color has one meaning everywhere - green up to date, amber something
  waits for you, gold favorites, red errors.
- **Three color styles, on top of light / dark / auto.** Joy-Con (the default: cyan to
  navigate, red for actions), Ownfoil-Plus (the logo's cyan) and Neon (red with cyan).
  The admin picks the one everyone sees, also on the login page, in the new
  `Settings > Appearance`; each browser can still choose its own from the theme menu.
  Contrast of text on the accent colors is at least 4.5:1 in all six combinations,
  which is why the red is a little deeper than a pure neon red.
- **Flat navigation.** The admin pages were behind `Admin` and a second row of tabs;
  now `Files`, `Tasks` and `Stats` are on the top bar, with counters for unidentified
  files and running tasks (the tasks one updates live on the Tasks page), and the rest
  under an `Admin` menu. URLs are unchanged. On phones, admins get a bottom bar with a
  `More` sheet for everything else.
- **Inter font**, served by the app itself like the other front-end libraries, so the
  UI still works on a LAN with no internet access.
- **Shared components** (page header, stat tiles, filter pills, toolbar, surfaces,
  status badges, empty states), shown first on the Dashboard, the login, the setup
  guide and the offline page. The library, the game page and the other admin pages
  adopt them in the next stages.

Stage 2, the **Library**, the page people open the most:

- **The library at a glance.** A header with the number of games, tiles for games
  with a pending update and games missing DLC (clicking one filters the grid), the
  total size for admins, and a bar with the share of games up to date. It replaces the
  one line of numbers above the grid.
- **One toolbar** instead of a row of separate blue buttons: search, sort, view, a
  *View* menu (page size, card size) and a *Filters* menu holding every filter group,
  with a dot when one is on.
- **Sorting by name or release date**, ascending or descending. The page never
  offered it. ("Recently added" only exists for files, so it isn't offered here.)
  Doing so found a GraphQL bug: `apps(orderBy: {field: RELEASE_DATE})` compared the
  app row's own date, empty for base games, so it didn't sort at all. It now uses the
  game's catalogue date, as the schema documents and `titles` already did - a DLC sorts
  with its game, as with `NAME`.
- **Filter pills with exact counts.** The common filters are one click, and each pill
  says how many results it gives. The counts come from one request built from the same
  variables as the grid, so a number is exactly what clicking it shows. *Update
  pending*, *Missing DLC* and *Up to date* cover the games you have, like the header
  tiles: something you don't own is never "up to date", so without that the first one
  would list every missing DLC in the catalogue.
- **New cards**: the cover, the name, publisher and year, and text badges for the
  state (update, missing DLC, complete) in the colors that mean the same everywhere.
  Two cards per row on phones.
- **Empty and error states**: no matches offers *Clear filters*, an empty library
  points admins to the library folders and to uploading, and a failed request says so
  with a *Retry* button instead of leaving an empty grid.
- **The page's JavaScript moved to `static/js/library.js`** (about 1,300 lines out of
  the template), and remembered preferences are now validated, so a stale or broken
  value can't break the page.

Stage 3, **a page per game** (`/game/<title ID>`), instead of the Library's details
pop-up:

- **Everything about a game in one place**, with its own address - to bookmark, share,
  open in a new tab or come back to with the browser's back button. What the pop-up
  showed and what was only in the list view (updates, DLC, files, downloads) are
  together now.
- **A header over the game's own artwork** with its state (in your library, update
  available, missing DLC, complete), *Download all*, *Edit metadata* and *Copy title
  ID*; detail tiles; the description; a screenshot gallery; the updates with a notice
  when the latest is missing; the DLC you have and the ones missing; and, for admins,
  every file with its verification.
- **Every way to a game leads there**: the Library's cards and icons are real links
  (middle-click works), a DLC card opens its game's page scrolled to that DLC, the
  list view's names link to it, and `Ctrl+K` opens a game's page directly instead of a
  filtered Library.
- Downloads keep the rule the server enforces (shop access plus Settings > web
  downloads), and metadata edits use the same overrides as before.

Stage 4, **Statistics and the Dashboard**:

- **Statistics read at a glance instead of as tables**: four main tiles, a donut of
  the space each format takes, a bar per library, a ring with how much of the library
  is verified (each status still opens its files), what you own of each content type,
  and the ten largest files, linked to their game. Downloads and duplicates keep every
  action, in the same cards as the rest. The charts are drawn with CSS, no chart
  library, so the page still works with no internet.
- **The Dashboard's alerts read as notices** in the color of what they mean, storage
  as a bar per library that turns amber and then red as space runs out, and the
  latest files and downloads show the game's icon and open its page. Recent downloads
  now carry their title id for that.
- Both pages' JavaScript moved out of the templates (`static/js/stats.js`,
  `dashboard.js`, with shared chart helpers in `charts.js`) - the Statistics template
  went from 1,300 lines to under 300.

Stage 5a, the **Files, Tasks and Services** pages:

- **The same look as the rest of the admin**: a page header, sections as cards. Files'
  state tiles carry one color per state, and the page's own pastel palette now comes
  from the design tokens, so it follows the chosen style in both modes.
- **A file leads to its game**: the title links in the file details pointed at a page
  that never existed (they ended up on the Library); they open the game page now.
- **Tasks read at a glance**: the running task's bar in the accent color, failed tasks
  marked red and scheduled ones amber, and each worker a card with a dot for its state
  (working, waiting, stopped). Worker cards no longer build HTML from task names.
- The Files and Tasks JavaScript moved to `static/js/files.js` and `tasks.js`, and a
  test now checks that every element the admin pages' scripts look up exists.

Stage 5b, the **Settings** page:

- **Any section one click away**: Settings was one long page of twelve sections with
  nothing but dividers between them. An index now sits beside them on desktop - fixed
  while you scroll, marking the section you're reading - and becomes a row of chips
  under the top bar on phones. A click scrolls there and updates the address, so a
  section can be shared or bookmarked, without filling the Back history.
- **Sections as cards**, with the same header as the other admin pages; sub-parts
  (compression, verification, organizer, clients, notification channels) sit inside
  their card, and the danger zone has its own red-edged card and its own link
  (`#Danger`).
- **Links into the page land in view**: links from the Dashboard, Ctrl+K, Files and
  Setup (to a section or to a single control) stop below the top bar and the chips
  instead of under them.
- The page's 1,340 lines of JavaScript moved to `static/js/settings.js`; the template
  went from 2,300 lines to about 1,000. This finishes moving the big templates'
  scripts out (Library, game page, Statistics, Dashboard, Files, Tasks and now
  Settings).

## [6.2.5.45]

Image vulnerabilities, from a Docker Scout report of 5 critical / 30 high.

- **Python dependencies: from 42 known vulnerabilities to none** (checked with
  `pip-audit`). They were all in three pinned packages, each with a fixed release:
  - **Pillow 12.3.0 -> 13.0.0** (39 of them, including the critical ones);
  - **strawberry-graphql 0.324.0 -> 0.339.1** (2);
  - **Werkzeug 3.1.8 -> 3.1.9** (1).
  Also gunicorn 26.0.0 -> 26.2.0 and setproctitle 1.3.7 -> 1.3.8. urllib3 - which the
  app needs, under `requests`, for TitleDB, artwork and notifications - is now pinned
  explicitly (2.8.0) instead of left to whatever `requests` resolved.
- **pip is removed from the final image.** The app never uses it at runtime, and it
  carries its own vendored copies of libraries (urllib3 among them) that scanners flag
  whenever they lag behind; the app's own urllib3 stays.
- **The 32-bit ARM builds (arm/v6, arm/v7) clean up for real.** Their build tools were
  installed in one `RUN` and removed in another, so they stayed in the image's earlier
  layer; install and cleanup are now a single step (`apk --virtual .build-deps`). And
  the runtime libraries Pillow and zstandard link against (libjpeg-turbo, zlib,
  libffi) are now installed explicitly - removing `jpeg-dev` used to remove
  libjpeg-turbo with it, which could leave Pillow unable to open JPEG artwork there.
  Unused cairo/pango/gdk-pixbuf build packages dropped.
- **New `.github/dependabot.yml`**: weekly PRs for outdated Python packages (minor and
  patch grouped in one PR, majors on their own), the base image, and monthly for
  GitHub Actions - with the test suite run on each.
- **New `Security` workflow** on every PR and weekly: `pip-audit` on
  `requirements.txt`, plus the image built and scanned with Trivy (fails on a fixable
  CRITICAL or HIGH vulnerability). It also lists the urllib3 copies inside the image
  and checks pip is gone.
- `requirements.txt` and `pyproject.toml` are checked to pin identical versions.
- New `tests/test_dependency_security.py` (5 tests).

## [6.2.5.44]

UI polish, from screenshots of a real 266-game library.

- **Card view: no more cut-off cards.** On a narrow card (6+ per row) the game info
  sits under the banner, and every card in a row stretches to the tallest one - but
  the info block didn't stretch with it, leaving a bare strip under shorter cards that
  read as the card being cut off. The info block now fills the card down to its edge,
  with the badges pinned to the bottom, so a row lines up.
- **A softer light theme**: warm off-white "paper" tones (the page `#eceae4`, cards
  and panels a step lighter) with charcoal text, instead of Bootstrap's stark white and
  near-black - easier on the eyes for long reading.
- **The light theme now covers the game cards too.** Card and List views were forced
  dark with `text-bg-dark` in both themes, which also left some text unreadable in the
  light theme (e.g. "Base game" and version labels in the List view, dark grey on the
  dark card). They follow the theme now; the dark theme looks exactly as before.
- **Tasks > History: 5 visible, the rest by scrolling, and a "Clear history" button**
  (new `DELETE /api/tasks/history`, admin only; queued, running and failed tasks are
  untouched).
- **Dashboard: "Recently added" and "Latest downloads" show 10, the rest by
  scrolling** (now up to 30 each, from 8 and 6).
- **Stats > Downloads: "Most downloaded", "By user", "By client" and "Latest
  downloads" show 10 rows each, the rest by scrolling, with the header row kept in
  view.** "Most downloaded" now lists up to 50 titles (was 10).
- **"Upload files" moved from the Files page to the dashboard**, next to the `Storage`
  heading (above the free-space figures). Finishing an upload refreshes the dashboard,
  so the new game shows in "Recently added". The dialog and its script are now a
  reusable partial (`_upload_modal.html`) and `static/js/upload.js`; the global search
  finds it under the dashboard ("upload", "subir").
- The row capping is one small helper (`static/js/scroll-limit.js`) that sizes each
  list from its rendered rows, so it's exact on a phone too, where rows wrap to two
  lines.
- New `tests/test_ui_polish.py` (13 tests).

## [6.2.5.43]

Performance for large libraries ("Etapa 4"), measured on a synthetic library of 6,000
games / 30,000 apps / 18,000 files rather than guessed. (WAL mode, `synchronous=NORMAL`
and a busy timeout were already set on the database.)

- **New indexes** (migration `d5e6f7a8b9c0`, applied automatically on start with the
  usual pre-migration backup):
  - `apps(title_id)`: every per-game recompute scanned the whole apps table. **The
    batch recompute after each TitleDB refresh went from 19.4 s to 3.8 s**, and each
    per-game lookup from ~1 ms to 0.05 ms.
  - `files(added_at)`: the Files page's default newest-first order and the dashboard's
    recently added list sorted the whole table on every page (4.1 ms -> 0.06 ms).
  - `files(library_id)`: the foreign key a library removal cascades through.
- **Adding a file no longer loads every path of its library**: `add_file` checked
  `filepath in get_library_file_paths(...)` - every path of the library, for every
  file - which on an 18,000-file first scan was ~8 ms per file, minutes in total. It's
  now one indexed lookup.
- **New: Prometheus metrics at `/metrics`** (library size, unidentified files, owned /
  complete / up-to-date games, files per verification status, tasks per status,
  downloads, disk space and reachability per library, backup count and age, users,
  shop visibility). Plain text format written by hand, so no new dependency; values are
  exact (no rounding of byte counts or timestamps). Needs an admin account (Basic Auth
  or a session) or the new `OWNFOIL_METRICS_TOKEN` bearer token. `Install.md` has a
  scrape config and alert examples.
- New `tests/test_performance_metrics.py` (11 tests).

## [6.2.5.42]

Phone layout fixes for the admin pages, found by going through every page at 375px.
None of the pages scrolled sideways; these are about how much fits on a screen.

- **Files: the six summary tiles are two compact columns on a phone** instead of one
  full-width tile per row, which took more than a full screen of scrolling before the
  file list itself. Now the list starts on the first screen.
- **Tasks: task names are no longer cut to a few letters on a phone** ("Daily …",
  "Updat…"): the date and details move to a second line under the name, which gets
  the whole width.
- **Admin tabs are one horizontally scrolling row on a phone** instead of wrapping onto
  two lines, and the current page's tab is scrolled into view (so `Stats` isn't hidden
  past the right edge).
- **Settings: half-width fields are full width on a phone** (worker count, intervals,
  region/language, ...), still half width from tablets up.
- Desktop and tablet layouts are unchanged.
- New `tests/test_mobile_layout.py` (5 tests).

## [6.2.5.41]

- **New: light / dark / automatic theme**, from a sun/moon menu in the navbar.
  Automatic follows the device's own setting and switches live when it changes. The
  choice is remembered per browser (localStorage) and applied by a small script in
  `<head>` before the first paint, so there's no flash of the wrong colors. Dark stays
  the default, so nothing changes for anyone who doesn't pick a theme. The UI was
  already built on Bootstrap's theme variables; game cards (card and list views)
  deliberately stay dark over their artwork in both themes, as do the "console screen"
  boxes on the Setup page and the navbar.
- **New: global search** (`Ctrl+K` / `Cmd+K`, `/`, or the magnifier in the navbar),
  on every page. Finds games in the library by name or title ID, files by name (admins
  only), and pages and settings sections by name or keyword in English and Spanish
  ("notificaciones", "backup", "usuarios", "discord"...), accent-insensitive. Arrow keys
  move, `Enter` opens: a game opens the library already filtered to it, a file opens
  the Files page filtered to it, a setting jumps to its section. A user without admin
  access only ever sees games and the pages they can open.
- New `/api/search` endpoint (shop access; files only for admins). The library page
  and the Files page now accept `?q=` to start pre-filtered.
- Settings sections that had no anchor now have one (`#Library`, `#Titles`, `#Media`,
  `#Shop`, `#Scheduler`, `#Workers`, `#Backup`), so links can jump straight to them.
- New `tests/test_theme_search.py` (13 tests); `test_settings_i18n`'s divider check
  now finds the sections by their ids, since their names also appear in the search
  list.

## [6.2.5.40]

- **New: dashboard**, now the landing page of `Admin` (and the first entry of its
  sidebar). At the top, only what needs attention, each linking to the page that
  fixes it: missing/invalid console keys, an unreachable library, under 5% free disk
  space, corrupt files, failed tasks, unidentified files, games with duplicate files,
  no backups yet - or "All good". Then four tiles (games with % complete / up to date,
  files and total size, downloads in the last 7 days, running and queued tasks), a
  free-space bar per library, the 8 latest added files and 6 latest downloads, and
  status badges for maintenance (next run), last backup, notifications and shop
  access. One `/api/dashboard` request of plain aggregate SQL, so it stays fast on big
  libraries.
- **New: installable app (PWA)**. The web UI can be installed on a phone, tablet or
  computer with its own icon and window, under the shop's name; an `Install app`
  button shows up in the navbar when the browser offers it. A service worker caches
  the static files (pages open faster) and shows a "can't reach the server" page with
  a retry button instead of a browser error when the server is down. Pages always come
  from the network, and the API, downloads, artwork and uploads are never intercepted.
  Browsers only allow this on HTTPS or `localhost`; on a plain-http LAN address
  nothing changes.
- **Fixed the web app manifest**: the old static `site.webmanifest` pointed its icons
  at `/web-app-manifest-*.png`, which don't exist at that path (the shop's catch-all
  route redirected them), so the app was never actually installable. It's now served
  at `/manifest.webmanifest` with the shop's name, correct icon paths (`any` and
  `maskable`), a dark theme color and shortcuts to the library and the dashboard.
- New `tests/test_dashboard_pwa.py` (12 tests).

## [6.2.5.39]

- **New: upload games from the web UI** (Files page > "Upload files", admin only).
  Pick the destination library, drop `nsp`/`nsz`/`xci`/`xcz` files or click to choose
  them, and they upload one after another with a progress bar, speed, and pause /
  resume / cancel per file.
- **Resumable**: files go up in 8 MiB chunks, each appended at the offset the server
  confirms. An upload is identified by library + file name + size, so if the
  connection drops, the tab is closed or the server restarts, choosing the same file
  again carries on from where it stopped instead of starting over. Unfinished uploads
  are listed in the same window (with a discard button) and removed automatically
  after 7 days without activity (at startup and in the daily maintenance window).
- **Works behind a reverse proxy with a small body limit**: if a chunk is refused with
  413 (nginx's default is 1 MB), the chunk size halves automatically down to 512 KiB.
  Network errors are retried with backoff, and an offset mismatch (a lost response, a
  second tab) is corrected from what the server actually has.
- **No multi-GB copy at the end**: the partial file is a hidden `.part` file in the
  target library itself (not a game extension, so scans and the file watcher ignore
  it), and finishing is a rename. The new file is then identified and processed like
  any other: `add_file` is queued explicitly so it works with the file watcher off.
- **Refused up front**: unknown library, wrong extension, a name already in the
  library, an unreachable library folder, or not enough free space for the rest of
  the file. File names keep brackets and accents (a `[titleId]` in the name is how a
  file is identified without keys); only path separators and characters no
  filesystem accepts are removed.
- Upload session metadata is a small JSON file per upload under `data/uploads/`, so
  it needs no database migration.
- `Install.md`: reverse proxy note on body size limits for uploads.
- New `tests/test_uploads.py` (24 tests).

## [6.2.5.38]

- **New: download history** (Stats > Downloads). Until now each file only had a
  counter; now every counted download is logged with **who** (the console's shop
  user, or the signed-in web user; none on a public shop), **which client** (Tinfoil,
  Sphaira, CyberFoil, the web UI's own download button, or "other"), **from which
  address** (the real one behind a reverse proxy) and **when**.
- The new section shows, for the last 7, 30, 90 or 365 days: total downloads and data
  served, a **downloads-per-day chart** (plain CSS bars - no chart library, so it works
  offline like the rest of the UI), the **10 most downloaded titles**, counts **per
  user** and **per client**, and the **50 latest downloads**. All-time total too.
- Logged on exactly the same 60-second per-file-and-address throttle as the existing
  counter, so a Sphaira HEAD-then-GET, a resumed download or a Range probe is one
  entry, not several.
- Each entry keeps its own copy of the file name and title, so the history still reads
  right after the file is deleted, renamed or reorganized (the link to the file is set
  to null instead of cascading the entry away).
- Kept for one year (older entries are pruned as new ones come in), and a "Clear
  history" button empties it without touching the per-file counters. A failure to
  write the log never affects the download itself.
- New `download_events` table: database migration `c4d5e6f7a8b9`, applied
  automatically on start (with the usual pre-migration database backup).
- New `tests/test_download_history.py` (15 tests).

## [6.2.5.37]

- **New: daily maintenance window** (Settings > Maintenance & backups). Off by
  default; once on, runs every day at a chosen time (server local time, `04:00` by
  default) and can:
  - **back up** the database, settings and console keys (on by default once the
    window is enabled), keeping the newest N (`7` by default);
  - **scan the libraries** - finds new and missing files and processes what's
    pending, useful with the file watcher off or on network shares;
  - **delete update files superseded by a newer version**;
  - **re-verify every file**, never / Sundays only / every day - unlike the normal
    verification, which only checks new files, this catches files damaged after they
    were added. Slow on big libraries, hence weekly as the suggested choice.
  Each job runs as its own task, so it shows on the Tasks page and one failing doesn't
  stop the others. The next run is shown next to the time, and is recomputed on
  every start (so a clock or timezone change, or turning it off while the server was
  down, never leaves a stale run behind). A failed backup still books the next day's
  run, and with notifications on it is reported as a failed task.
- **Backups**: one zip per backup in `config/backups/` (the persistent config volume)
  with `ownfoil.db`, `settings.yaml` and `keys.txt`. The database is copied with
  SQLite's online backup API, so the snapshot is consistent even while workers are
  writing, and each zip is written under a temporary name and renamed into place, so
  an interrupted backup never leaves a truncated file that looks valid. TitleDB and
  artwork are left out: they're downloaded again on their own.
- **"Back up now" button and backup list** in the same section, with download and
  delete per backup (admin only; names are matched exactly, so the endpoints can't be
  pointed at any other file). Restoring is a manual step, documented in the section
  and in `Usage.md`.
- New `tests/test_maintenance_backups.py` (20 tests).

## [6.2.5.36]

- **New: push notifications** (Settings > Notifications), through **Discord**,
  **Telegram**, **ntfy** and a **generic JSON webhook** (for Home Assistant, n8n,
  scripts...), any combination at once. Off by default. Four events, each with its own
  checkbox:
  - **A game, update or DLC is added to the library** - announced on a file's first
    identification only, so a later re-identify pass (e.g. after uploading keys)
    doesn't announce the whole library again.
  - **A new update or DLC is released for a game you have** - checked after every
    TitleDB refresh, for titles whose base game is in the library. Adding a new game
    doesn't announce its existing updates/DLC as "new", and neither does the very
    first refresh of an empty database.
  - **Verification finds a corrupt file** (the CORRUPT status only - repacks and
    modified files don't trigger it).
  - **A background task fails**, with the task name and error.
- **Grouped, not spammed**: events are collected for 20 seconds after the first one
  and sent as one message per event type (up to 15 lines, then "...and N more"), so a
  scan adding 200 files sends one message instead of 200, and stays clear of Discord's
  and Telegram's rate limits.
- **Messages in English or Spanish**, chosen in the same section (independent of the
  browser's UI language).
- **"Send test" button** that uses the form as filled in, even before saving, and
  reports each channel's result separately (e.g. "Test sent to: discord · telegram
  (Failed: HTTP 401)").
- A channel that's down never fails a scan or a task: delivery errors are only logged.
- ntfy is published through its JSON API, so titles with accents (game names,
  Spanish texts) arrive intact; an access token is supported for protected topics.
- The "without sensitive data" settings export also leaves out the Discord/webhook
  URLs and the Telegram/ntfy tokens.
- New `tests/test_notifications.py` (21 tests).

## [6.2.5.35]

Quality and infrastructure ("Etapa 1").

- **The test suite now runs in CI.** New `.github/workflows/tests.yml` runs pytest on
  Python 3.14 (the Docker image's version) on every push and pull request. Until now
  the ~2,000 tests only ever ran by hand.
- **The Docker image is only published from code that passes the tests**:
  `docker.yml` calls `tests.yml` first (`needs: tests`), for tag builds and the weekly
  rebuild alike.
- **New `/api/health` endpoint** (no login needed, reveals nothing beyond "up" and
  whether the database answers; 503 if it doesn't). The image has a `HEALTHCHECK` on it,
  so `docker ps` shows `healthy`/`unhealthy` and orchestrators can restart a stuck
  container. The Helm chart's readiness probe uses it too (it used to probe `/`,
  which is a login redirect on a private shop) and gains a liveness probe.
- **The web UI no longer depends on any CDN.** Bootstrap 5.3.1, Bootstrap Icons
  1.11.1 and jQuery 3.6.0 are served from `app/static/vendor/` (unmodified upstream
  files, hashes checked against the CDN's own SRI values - see
  `app/static/vendor/README.md`), so a shop on a LAN without internet access, or
  behind a filtering DNS, still gets a working interface. Font Awesome was dropped
  entirely: it was loaded on every page but not a single icon used it.
- **Fixed the 96x96 favicon link**, whose `sizes` attribute had ended up inside the
  file name (`favicon-96x96.png" sizes="96x96`), so browsers never found it.
- **The shop now reports its real version** to clients (OPTIONS handshake, LAN
  discovery) instead of `unknown`: the Docker image doesn't install the package, so
  the version is now read from `pyproject.toml`, which the image now ships.
- **Fixed `Files.last_attempt` defaulting to the server's start time**:
  `default=datetime.datetime.now()` was evaluated once, at import, so every new file
  got the same timestamp until the next restart. Now `default=datetime.datetime.now`.
- **`pyproject.toml` points at this fork** (homepage, repository, issues, changelog;
  upstream kept as its own link, original author credited, fork maintainer added).
- **Tests: fixed the capture fixture building mixed-separator paths on Windows**
  (`C:\...\library\Test Game/file.nsp`), which made 11 Sphaira download tests fail
  when the suite ran on Windows. A real scan never stores such paths; only the fixture
  did.
- **Restored `app/data/titledb/languages.json` to the repository.** The placeholder
  Settings reads before the first TitleDB download had silently dropped out of git
  (`/app/data/` in `.gitignore`), so the Docker image shipped without it and a fresh
  install's Settings page returned 500 until TitleDB finished downloading. The new CI
  caught it on its first run. `.gitignore` now un-ignores that one file explicitly.
- New `tests/test_ops_hardening.py` (15 tests).

## [6.2.5.34]

Security hardening ("Etapa 0"). **Upgrading signs everyone out once** - the old
cookie-signing key is gone, so every existing browser session has to log in again.
Console clients (Tinfoil, Sphaira, CyberFoil) use Basic Auth and are unaffected.

- **Login cookies are now signed with a per-install random key.** The Flask
  `SECRET_KEY` used to be a constant in `app.py`, public on GitHub: anyone could forge
  a session cookie for user id 1 and get admin access on any install. It is now read
  from `OWNFOIL_SECRET_KEY`, or generated once with `secrets.token_hex` and stored in
  `config/.secret_key` (created `0600`, race-safe with `O_EXCL`).
- **Session and remember-me cookies are `SameSite=Lax`**, so a page on another site
  can't make a signed-in admin's browser submit a settings import or a keys upload.
- **The login no longer works as an open redirect**: `next` must be a local path
  (`https://…`, `//host`, `/\host` and `scheme:` all fall back to `/`). It is now also
  carried through the login form, so being sent to `/login` from an admin page brings
  you back to that page afterwards (before, it always landed on `/`).
- **Web login brute-force guard**: 5 failed attempts for the same username from the
  same address within 15 minutes lock that pair until the window passes (HTTP 429).
  Keyed per address *and* username, so one mistyped password behind a reverse proxy
  doesn't lock everyone else out.
- **The login page now says when the credentials are wrong** (it used to just reload
  silently) and keeps the typed username.
- **Users can be edited**: the pencil button in Settings > Authentication (which was
  always disabled) opens a dialog to change permissions and, optionally, the password.
  New `PATCH /api/user` endpoint, admin only.
- **The last admin account can no longer be deleted or demoted** - with no admin left,
  authentication switches off entirely and the server is open to anyone on the network.
- **Usernames in the users table are escaped** - they were inserted as raw HTML.
- **"Without sensitive data" settings export**: leaves out the Tinfoil key pair and
  the saved `hauth` values, for sharing the file. Importing it keeps the current ones.
- New `tests/test_auth_hardening.py` (26 tests).

## [6.2.5.33]

- **Fixed the file watcher wiping the whole library registry when a disk disconnects**
  (reported directly: with "Vigilancia de archivos" on, unplugging/losing the drive
  cleared everything, forcing a full re-scan and re-verify). The scan paths already
  had an offline guard (`_library_looks_offline` plus a >50%-missing sanity check),
  but the watcher's own `handle_file_deleted` / `handle_dir_deleted` tasks did not:
  an unmounted USB drive or dropped share reaches the watcher as a flood of delete
  events, and each one deleted its row unconditionally. Both tasks now go through
  `deletion_event_is_trustworthy`: a delete is only acted on when the library root is
  online and non-empty **and** the path is really gone. Real deletions - from the web
  UI or straight off the disk - still clean the registry exactly as before; a
  disconnected disk leaves every row (and its identification/verification state)
  untouched, and reconnecting needs no re-verify.
  - Known tradeoff, same as the scan guard: deleting *every* file in a library by hand
    leaves its rows until the library itself is removed in Settings, since an empty
    root is indistinguishable from an unplugged drive.
  - New `tests/test_watcher_delete_safety.py` (6 tests; the 4 disconnect cases fail on
    the old code).

## [6.2.5.32]

- **Gave `README.md` the same "more convincing" rewrite as `DOCKERHUB.md`**,
  requested directly right after it. The intro and "About this fork" section now
  lead with why to actually use this fork (verified fixes, a weekly-rebuilt and
  security-patched Docker image) instead of starting straight into a feature list,
  and mention the same newer features the old text left out - the Files admin page
  and LAN discovery. No change to the legal fork notice, the image gallery, or the
  Installation/Usage/Credits sections.

## [6.2.5.31]

- **Rewrote the Docker Hub overview page**, requested directly ("algo mejor mas
  convincente"): leads with why to actually pull this image (weekly-rebuilt,
  security-patched, multi-arch, verified-against-real-clients fixes) instead of
  starting straight into a feature list, and folds in newer fork features the old
  text never mentioned (the Files admin page, native Sphaira/Tinfoil/CyberFoil shop
  support with LAN discovery, the tie-break options for duplicate resolution).
- **New `DOCKERHUB.md`** is now the single source of truth for that text, and a new
  `.github/workflows/dockerhub-description.yml` pushes it to Docker Hub automatically
  whenever it changes on `main` (via `peter-evans/dockerhub-description`, reusing the
  same `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN` secrets `docker.yml` already needs) -
  this fork has no Docker Hub push access from here to update the page directly, so
  this makes the next edit to one file the only step, instead of a manual copy/paste
  into Docker Hub's own editor every time. Kept as its own workflow, deliberately
  separate from the image build: editing the description shouldn't trigger a full
  multi-arch rebuild, and a broken build shouldn't block a description update.
  **Note:** the Docker Hub access token needs "Read & Write" permission for this step
  specifically - a token scoped only for pushing images can still fail here even
  though `docker.yml` works fine with it.
- Lightly reworded `README.md`'s own opening line to match, for consistency between
  the two.

## [6.2.5.30]

- **Filter dropdown (Biblioteca and Administración) no longer highlights the whole
  row on hover.** Bootstrap's default `.dropdown-item:hover` paints a grey background
  behind the entire row hosting a filter's radio buttons, not just the one under the
  cursor - the per-button highlight was already correct, so the row-level background
  is now turned off for these specific rows (`.filter-group-item`), leaving only the
  hovered/checked button lit up, as requested directly from a screenshot.
- **List view: the divider line above the base-game row now always shows**, even for
  a title with no Updates/DLC. It used to only appear because Bootstrap's
  `list-group-flush` draws a border *between* rows - with a title's only row being
  the base game (nothing else under it), there was no second row to draw that border
  against, so the line silently vanished for exactly the titles that have the least
  going on underneath them. Scoped to the outer list only (`.list-top-group`), so the
  nested Updates/DLC collapsible sections keep their normal behavior.
- **Card view: the type/version/DLC badges no longer overlap the title on a narrow
  card.** There was already a fix for this, but it only keyed off the browser
  *window's* width (`@media (max-width: 767.98px)`), so it only ever helped on a
  phone - a card can go just as narrow on a wide desktop window once the card-size
  slider packs 6-8 cards into a row, which is what the reported screenshot showed.
  Switched to a `@container` query keyed off the card's own rendered width
  (`.game-card` now establishes an inline-size container), so the same "badges move
  below the title instead of floating over it" behavior kicks in whenever the card
  itself is too narrow, regardless of window size. No change to the badges/overlay
  themselves otherwise - same look, same position, whenever there's room for it.

## [6.2.5.29]

- **Moved the "Show game background image" switch above "Enable organizer"** in
  Ajustes → Organizador, requested directly.
- **Lightened the list-row text shadow when the background image is off.** With no
  banner behind the text any more, the full-strength shadow (tuned for reading over a
  busy image) just read as bold/harsh over a flat background. A new `.no-banner` class
  (toggled by the same `SHOW_GAME_BACKGROUND_IMAGE` flag, in `renderListView`) lightens
  `.list-card-body`'s `text-shadow`/icon `drop-shadow` in that case; with the
  background on, the shadow is exactly what it was before.
- **Repo hygiene: added `.gitignore`/`.dockerignore`, requested directly ("no queden
  datos comprometedores").** Auditing what's actually tracked turned up real runtime
  files committed by mistake in a prior local run - `app/config/settings.yaml`,
  `app/config/titles.db` (a fresh/default config and an empty titledb cache, not
  personal library data, but still generated local state that should never be
  committed), plus a stray `.pytest_cache/`. All removed from tracking. Neither
  `app/config/` nor `app/data/` (besides the one intentional placeholder,
  `titledb/languages.json`) nor Python/pytest caches can land in the repo again.
- **Docker Hub vulnerability hardening**, requested directly after a scan showed 5
  critical / 30 high / 16 medium / 2 low / 1 unknown findings on the published image.
  Investigated rather than guessed: `.github/workflows/docker.yml` - the file
  `tests/test_branding.py`'s own `test_docker_image_is_published_under_the_new_dockerhub_repository`
  (a long-standing failure every run this session reported as "pre-existing,
  unrelated") expects to exist - **never actually existed in this repo's real
  history**, confirmed against the pushed `origin/main`, not just this clone. With no
  automated rebuild at all, nothing ever picked up newer Alpine/Python security
  patches after an image was pushed - almost certainly the main driver behind the
  count climbing over time.
  - **Added the missing `.github/workflows/docker.yml`**: builds and pushes the same
    four platforms (`amd64`, `arm64`, `arm/v7`, `arm/v6`) on a version-tag push, with
    `pull: true`/`no-cache: true` so it always starts from today's base image rather
    than a cached one, plus a **weekly schedule** that rebuilds `latest` from the
    same source just to pick up upstream patches even between releases - the actual
    lever against vulnerabilities silently accumulating. Needs two repo secrets to
    push for real: `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (a Docker Hub access
    token, not the account password).
  - **Dockerfile now runs `apk upgrade` alongside `apk update`** before installing
    anything, so bash/su-exec and the build toolchain all come from an already-patched
    package index, not whatever shipped frozen in the base layer.
  - **Replaced `sudo` with `su-exec`** (Dockerfile and `docker/run.sh`): the image only
    ever used sudo for one privilege-drop, a job `su-exec` is purpose-built for at a
    fraction of the size - and removes sudo's own real CVE history
    (e.g. CVE-2021-3156, CVE-2023-22809) from the image entirely.
  - Could not actually pull a base image or run a live scan from this sandbox (Docker
    Hub registry access is policy-blocked here), so these are the real, verifiable
    structural fixes rather than a guessed-at vulnerability count - the real number
    will show up in Docker Hub's own scan after the next push.
  - New `tests/test_docker_hardening.py` (6 tests) plus confirmation that the
    long-standing `test_branding.py` failure is now fixed as a direct side effect.
- **Removed the dead `titledb/images.py` image cache (and its 3 orphaned test files,
  10 tests).** This module and a `/api/titledb-image/...` route it was meant to back
  arrived from an unrelated branch with no route or task ever wired up - the 10 tests
  against it were failing on every run. Before implementing the missing pieces,
  `app/tasks.py`'s own comments turned up the real story: this exact cache was already
  superseded by the newer "Local artworks" pipeline (`media.py`, `/api/media/...`,
  `download_media_task`), which is live and reads/writes artwork for every Icon/List/
  Card view and the shop API already. Finishing the old module would have stood up a
  second, duplicate image cache competing with the one actually in use, so it and its
  tests were deleted instead. Full suite is green with no replacement test needed -
  nothing calls the removed module, and the live pipeline already has its own
  coverage (`tests/test_download_media_task.py`).

## [6.2.4.29]

- **New setting: "Show game background image in Library list view"** (Ajustes →
  Organizador), requested directly. A switch, on by default (today's look is
  unchanged for anyone who doesn't touch it), that turns off each game's background
  artwork (`.list-banner-strip`) behind its row in the Library page's **List view**
  only - the small cover icon on the left (`.list-cover`) keeps showing regardless,
  as asked. Does not touch the Card grid view or a game's own detail popup, neither
  of which pairs a background with a separate icon the way the List view does.
  - New `library.management.organizer.show_background_image` setting (default
    `true`), stored alongside the rest of the Organizer section even though it's a
    display preference rather than a file-organization one, by explicit request -
    it's excluded from the organizer "naming signature" so toggling it never
    triggers a re-organize of already-organized files.
  - `app.py` passes it into the Library page as `show_game_background_image`; a new
    `SHOW_GAME_BACKGROUND_IMAGE` JS const in `index.html` gates only the
    `.list-banner-strip` append in `renderListView` - a one-line, narrowly scoped
    change next to the icon's own unconditional append.
  - New `tests/test_library_background_image_toggle.py` (default-on, persistence,
    round-trip through `/api/settings`, the JS gate itself, and translated
    label/help text) plus matching assertions added to `test_settings_i18n.py`.

## [6.2.4.28]

- **Fixed install/DLC regression on a title's own detail screen, reported against the
  Switch client directly** (Sphaira, in Discovery mode): opening a specific game and
  tapping Install did nothing - no network request at all - and that game's DLC
  showed with the base game's own id instead of its name, with no icon. The
  catalogue list was unaffected (its version display, fixed in 6.2.4.24, was already
  correct), which narrowed this to the `title(titleId:)` detail query specifically.
  Investigated the same way as the rest of this audit: cloned Sphaira's own source
  ([NaGaa95/sphaira](https://github.com/NaGaa95/sphaira)) to read the exact GraphQL
  query it fires on that screen (`TITLE_QUERY` in `ownfoil_api.cpp`) rather than
  guess, and compared it against this fork's schema and resolvers. Two compounding
  bugs, both in `app/gql/`, not upstream regressions (upstream's download mechanism
  is architecturally different and never shared this code path):
  - **`Selection.child()` (`selection.py`) returned on the first field it found with
    the requested name, instead of merging every differently-aliased selection of
    that field.** `TITLE_QUERY` nests `apps` three times under one `title(titleId:)`
    query - `base:`, `updates:`, `dlc:` - each with its own arguments and its own
    sub-selection. Only the `dlc:` alias asks for `titledb{name ...}`, so
    `resolve_title`'s `apps_sel.has("titledb")` check - built from whichever alias
    `child("apps")` happened to return first - came back false, and no DLC ever got
    its titledb row hydrated: the client fell back to the raw app id, with no icon.
    Fixed by merging sub-selections across every alias of a field, the same way this
    file already exists (identically) in upstream - a straight, exact port.
  - **`resolve_title`'s `want_apps_downloadable` flag only checked for
    `downloadableFile`, not for `downloadUrl`/`downloadSize`/`downloadExtension`
    directly - unlike `resolve_apps`'s equivalent flag, which already checked all
    four.** `TITLE_QUERY`'s `base:` alias asks for those three fields directly and
    never asks for `downloadableFile`, so `files_loaded` never got hydrated for the
    base app under this query path, `downloadUrl` resolved to null, and Sphaira had
    nothing to install - with no request ever reaching the server, matching exactly
    what was observed. `resolve_titles` (the plural query) had the identical gap;
    fixed both the same way, mirroring `resolve_apps`'s own already-correct check.
  - Two new regression tests in `tests/test_gql_sphaira_schema_compat.py`, built from
    `TITLE_QUERY`'s real aliased shape, confirmed to fail against the pre-fix code
    and pass against the fix.

## [6.2.4.27]

- **Fixed the Pending tab in `/admin/files` showing raw internal stage names**
  ("organize", "verify", "compress") instead of a human label. Flagged as a
  deliberately-unfixed finding from the 6.2.4.26 translation pass (so as not to mix
  an unrelated fix into that batch); fixed now as its own small, focused change. The
  values come straight from `tasks.STAGES`' own internal identifiers (used
  everywhere else in the codebase as plain strings) - a new `PENDING_STAGE_LABEL`
  map in `files.html`, fed by the `I18N` bridge, humanizes (and translates) them
  before they're joined into the detail column.

## [6.2.4.26]

- **Full Spanish/English translation coverage for `/admin/files`** (item 2.4 of the
  audit request). This page had zero `t()` calls - every other admin page is
  bilingual via the `ownfoil_lang` cookie, but Files was built almost entirely in
  client-side JS (filters, the file table, the duplicates/outdated comparison
  tables, the file drawer), which never passes through Jinja at all. Fixed with the
  same two-part approach: the static chrome (heading, tab descriptions, setting
  labels, toolbar) now uses ordinary `{{ t('files.xxx') }}` calls; everything built
  in JS reads from a new `const I18N = {...}` object populated server-side via `t()`
  - the exact same bridge pattern the Library page's own `index.html` already uses
    for its Card/List view text, just not previously extended to this page.
  - ~165 new `files.*` keys in `i18n.py`, with real Spanish text throughout (not
    English duplicates), matching this fork's existing tone.
  - Pure text-externalization: no behavior, layout, or visual change. The English
    text in every converted string is byte-for-byte identical to what used to be
    hardcoded, so existing tests asserting on that English text (duplicate-reason
    labels, the "Prefer larger on tie" toggle, the search placeholder, etc.) needed
    no changes.
  - New `tests/test_files_i18n.py` covering both languages for the static chrome and
    for the `I18N` bridge object, plus a couple of JS call sites that now read from
    it instead of a literal.
  - **Noticed, not fixed, per the "no cambios a ciegas" instruction:** the Pending
    tab's per-file detail text (`r._stages.join(' · ')`) shows raw backend stage
    identifiers (e.g. `organize`, `verify`, `compress`) rather than a humanized,
    translated label - this isn't a hardcoded English string to move into i18n, it's
    a small missing polish step (the stage names were never run through `humanize()`
    at all). Flagging it rather than folding it into this change.

## [6.2.4.25]

- **Added "prefer multi-content files" as a new, opt-in tie-break setting for
  automatic duplicate resolution** (`Settings > Duplicate files`), matching upstream
  2.5.0's own "Prefer multi-content files" option - but placed differently on
  purpose, per an explicit decision made for this fork: upstream checks it *before*
  verification rank, so a multi-content bundle can beat an individually-verified file
  even when the bundle itself verified worse. Here, `prefer_multicontent` only ever
  breaks a tie *after* this fork's own existing verification-rank gate has already
  narrowed the group down to files sharing the single best Valid/Repack/Corrupt
  verdict - it can never choose a worse-verified bundle over a validly-verified
  individual file. It sits first in the existing tie-break chain (ahead of the
  compression and size preferences), since none of those three settings interact:
  turning one on never turns on another, and each only ever narrows a tie the
  previous one left unsettled.
  - `app/library.py`'s `duplicate_winner_with_preferences()` gained the new
    `prefer_multicontent` parameter; `app/tasks.py`'s `resolve_duplicate_files_task`
    reads the setting (`library.management.duplicates.prefer_multicontent`, off by
    default) and wires it through.
  - New checkbox in Settings, greyed out together with the other two tie-break
    controls whenever "Automatically resolve duplicate files" itself is off.
  - Full i18n coverage (en/es) for the new setting, following the existing
    tie-break strings' own wording and level of detail.

## [6.2.4.24]

- **Fixed a game's real version showing as "v0" (or "v65536", "v131072"...) on
  `/admin/files`.** Those are the raw Nintendo version counters - multiples of 65536,
  so a perfectly normal first release ("1.0.0") is 0 - and this fork never read the
  human-readable string a game actually reports about itself ("1.0.0", "1.2.1"...),
  unlike upstream 2.5.0, which has always had this. Ported the missing piece: at
  identification time, each content's own Control NCA is now also read (a small,
  separate, best-effort pass alongside the existing CNMT identification - a failure
  reading it, or a DLC that carries no Control NCA at all, never affects whether
  identification itself succeeds), its display version is stored on the matching
  `Apps` row (new `display_version` column + migration), exposed over GraphQL as
  `App.displayVersion`/`AppVersion.displayVersion` (previously present but hardcoded
  to always return `null`), and preferred by `/admin/files`' own version column,
  falling back to the old `v{appVersion}` form exactly as before when nothing has
  been read yet - matching upstream's own fallback behaviour.
  - **Only ownfoil's own NACP-parsing module was ported** (the part that reads
    `control.nacp`'s DisplayVersion field), trimmed to that one field - upstream's
    version of it also reads per-language name/publisher/icon out of the same
    container, which this fork already gets from titledb instead and has no use for
    here. The NCA-opening mechanics it needed (reading a Control NCA out of a
    `meta_only`-opened container by its own partition table) were ported alongside it
    in `containers/container.py`, since nothing here previously had a reason to open
    anything but the CNMT.
  - **Existing identified files are not retroactively affected.** `display_version`
    only gets filled in the next time a file is (re-)identified - there is no bulk
    backfill task, deliberately: this fork already discourages unnecessary
    re-scanning of a working library, and adding one here would be exactly that.
    Forcing a re-identify of an already-identified file (there isn't a dedicated
    button for this today - deleting and re-adding it, or clearing `identified`
    directly, both work) is what picks the version up for a file added before this
    change; anything identified from now on gets it automatically, with no extra step.
  - A transient Control NCA read failure on a *later* re-identify of an already
    versioned file can never blank out a value a previous pass already found - the
    database upsert only overwrites `display_version` when the new read actually
    produced one.

## [6.2.4.23]

First batch from the full comparison-audit against upstream 2.5.0 (duplicate deletion,
local/remote access, installs, compression, admin/files covers, Docker note). Each item
below was independently verified against the real code of both before changing anything.

- **Fixed duplicate files reappearing after a rescan.** `_delete_file_from_disk` used to
  swallow an `os.remove()` failure (permissions, a locked handle, a flaky network mount)
  with nothing but a log line, and its three callers (the Files page's per-row Delete
  button, and the admin app/title delete actions) deleted the database row regardless -
  so the row vanished while the physical file stayed exactly where it was, and the next
  scan picked it back up and reported it as a "new" duplicate. Each caller now only
  deletes a row once its file is actually confirmed gone from disk; a file that fails to
  delete keeps its row (and, for `deleteAppRecord`/`deleteTitleApps`, keeps that one
  app's row too, without blocking any of its siblings from completing normally).
- **Fixed "the shop did not indicate how to install this" on Sphaira.** Its file lookup
  resolved by filename alone, ignoring which library/folder the request was actually for
  - so two files sharing a filename across libraries or folders (organize-by-language
    makes this common) could resolve to the wrong one, or fail to resolve at all. It now
  matches the full virtual path against every library, same as upstream, while keeping
  this fork's own response/download-counting code.
- **Fixed the Files admin page's manual Compress/Verify buttons doing nothing with the
  matching Settings toggle off.** `compress_file_task`/`verify_file_task` lost their
  `manual` bypass parameter at some point - the global "compression enabled"/"automatic
  verification" toggles are meant to control only the automatic pass during a scan,
  never whether an admin can trigger either one by hand.
- **Fixed the Setup page's "Local"/"Remote" connection-instructions tabs** disappearing
  down to just "Remote" (and the local address going blank) whenever viewed through the
  configured public/remote host - same root cause as the Discovery section fixed in
  6.2.4.22, just a second place it was wired the same way. Both tabs, and a real local
  address, now always show: which URL loaded the page says nothing about which access
  method actually works for the Switch.
- **Fixed missing covers/icons on the Pending, Duplicates and Outdated updates tiles.**
  Unlike the main Files table, these three never ran their rows through the `apps`
  hydration the Files admin page's JS actually queries (`apps { title { name iconUrl
  } }`) - so a file's `apps` always came back empty there, even fully identified ones,
  and the UI fell through to its "?" placeholder.
- **Restored the Docker discovery note's styling on `/admin/services`** to match
  upstream's: a yellow warning alert with an icon and `<code>`-highlighted flags
  (`--network host` / `network_mode: host`), instead of a plain blue box with the
  markup stripped - while keeping this fork's own longer wording (it also covers the
  Windows firewall, which upstream's note doesn't mention).

## [6.2.4.22]

- Fixed the Setup page's entire "Discovery" section silently disappearing (not just
  its banner - the heading, the instructions, everything) whenever an admin viewed
  `/setup` through their configured public/remote domain instead of a local address,
  even when they were on the same WiFi as their Switch at the time. The section was
  gated by `show_local_tab`, which exists to hide the *local address/port* fields
  (meaningless once you're definitely remote) - but Discovery itself is a LAN UDP
  broadcast capability of the server, unrelated to which URL the admin's own browser
  happened to be using to view the page. The Discovery heading is now shown whenever
  Discovery is enabled (or the viewer is an admin, same as before) regardless of
  `show_local_tab`; the local address/port instructions elsewhere on the page keep
  their original, correct gating.

## [6.2.4.21]

- Ported the Files page's "Duplicates" tab to upstream 2.5.0's own comparison-table
  design: one column per physical copy (instead of a plain stacked list of
  neutral "Keep this copy"/"Delete" button pairs), with rows for the attributes
  that tell the copies apart (version, verification, compressed, organized,
  added, size), the recommended copy's column marked green "Keep", a losing
  copy's column marked red "Delete" with the specific reason it lost, and the one
  attribute cell that explains that reason highlighted amber. A tied group with no recommended
  copy (this fork's own settings left the tie unresolved - the exact Torchlight
  III scenario reported) still renders every column neutrally with no fabricated
  winner, same as before. Also added the bottom summary bar's "Delete N file(s)"
  bulk action (the button and its markup already existed in `runRemoval()`, it
  was simply never wired to anything), and a second "Prefer larger on tie"
  toggle next to "Automatic resolution", matching upstream's own two-control row.
  The group header's icon placeholder is now a real title icon when one is
  available, same oversight fix.
  **Deliberately not** ported 1:1: upstream's reason for a losing copy is always
  "Added later" (it breaks ties by `addedAt` with a separate "Prefer bundles"
  setting) - this fork's own `duplicate_winner_with_preferences()` never compares
  timestamps at all, it ranks by verification status (Valid > Repack > Corrupt),
  then its own compression preference, then size if "prefer larger on tie" is
  on. So the reason text here says "Worse verification" / "Not the preferred
  compression" / "Smaller copy" (whichever one this fork's logic actually used),
  falling back to a generic "Not the recommended copy" only when none of those
  individually explains it. Upstream's separate "Prefer bundles" setting has no
  equivalent here and was not added - this fork already has its own, different
  tie-break settings (compression preference, prefer-larger-on-tie) built
  earlier in its own history, and this change is a visual/interaction port, not
  a replacement of that feature set.

## [6.2.4.20]

- Fixed the Files page's "Content" filter chip (Base/Update/DLC/Bundle) silently
  doing nothing: `FileFilter` had no field for it at all, so picking "Base" kept
  showing Update/DLC rows too, since the server-side `files` query the table
  actually fetches from was never constrained - the client-side match function
  the chip used was wired up for a filtering path the Files page's "all files"
  table doesn't take (that path is only used for the duplicates/outdated groups
  view). Added `FileFilter.content` (`[FileContentKind!]`, matching ANY of the
  given app types or `MULTI` for a bundle file) and wired the chip to it.

## [6.2.4.19]

- Fixed the Files page's "Duplicates" tile undercounting: it only summed a group
  toward the count/bytes-to-free figures when the backend had a single confident
  automatic pick (`recommendedKeepId`), so a group tied at the best verification
  rank (two files both `Repack`, say - common without "Prefer larger on tie"
  turned on) silently contributed nothing to the tile, even though the group was
  still listed below for manual resolution. The tile now counts every duplicate
  group, estimating "to free" conservatively (everything but the single largest
  copy) when there's no recommended winner yet.

## [6.2.4.18]

- Settings > Workers now has a "Max concurrent network tasks" control, alongside
  the existing "Worker count" and "Max concurrent I/O tasks" ones. The backend for
  this was already fully built and already working - a per-concurrency-group task
  cap (`tasks.blocked_task_names`, with `download_title_media` already registered
  under the `net` group) and a real worker-process pool that rescales itself when
  settings change - it just had no default limit and no way to set it from the UI,
  so artwork downloads ran with no cap at all. `POST /api/settings/worker` now
  validates and stores every concurrency group `DEFAULT_SETTINGS['worker']
  ['group_limits']` declares (`io` and now `net`), not just `io`, with the same
  per-field validation either way.
- Settings page: toggles that render as plain checkboxes instead of on/off
  switches now match upstream 2.5.0 again (`Delete older updates`, `Compress
  files`, `Verify files`, `Enable organizer`, and the three client-enabled
  toggles, plus this fork's own `Web downloads` and `Auto-resolve duplicates`) -
  they'd silently lost their switch styling at some point; secondary/nested
  options (`Remove empty folders`, `Windows compatible filenames`, `Encrypt
  shop`, etc.) correctly stay plain checkboxes, same as upstream.
- Settings page: several help texts lost their `<code>`-highlighted technical
  terms (`NSZ`/`XCZ`, `NCA`, `https`, `X-Forwarded-Proto`, the template attribute
  syntax, the scheduler interval format) when they were moved into translatable
  i18n strings - restored across both English and Spanish.

## [6.2.4.17]

- Fixed a regression from 6.2.4.16: `/api/media/...` (the web library's own cover
  art requests) returned 401 on a private shop even for a signed-in admin, because
  the route's `file_access` gate only ever checked HTTP Basic Auth, never the
  session cookie a plain `<img src>` request carries. It now goes through
  `auth.resolve_shop_caller` - session, Basic Auth, or a public shop, admin bypass
  included - the same gate GraphQL has used since 6.2.4.13.
- `Title.screenshots` is now a parametrized `screenshots(size:): [Image!]` field,
  matching upstream 2.5.0's `icon`/`banner` shape instead of the flat `[String!]`
  it shipped as - Sphaira's title-detail query asks for two renditions of the same
  list (a small one for a grid, a larger one for a viewer) in one query, which the
  flat shape couldn't express. Resolved through Local artworks the same way
  icon/banner are, falling back to the titledb hotlink at its native size for any
  screenshot with no local copy.
- Added `App.downloadUrl` / `downloadSize` / `downloadExtension`, so a shop
  client's catalogue query can read where to download an app and what it is
  without a separate `downloadableFile` round trip. Deliberately scoped down from
  upstream's opaque-token, multi-file dedup-preference system: these name the same
  file `downloadableFile` already resolves (an app's first owned file) and reuse
  the existing `/api/get_game/<id>` route, rather than a new token-addressed one.

## [6.2.4.16]

- Unified artwork on one pipeline, matching upstream 2.5.0: the web library page
  (Card/Icon/List views) now reads `icon`/`banner` straight off the same GraphQL
  `titledb`/`title` fields a shop client (Sphaira, Tinfoil) already does, resolved
  through Local artworks (`/data/media/`) or the titledb hotlink otherwise. Removed
  the separate, older `/data/titledb/images/` cache it used to go through instead
  (`titledb/images.py`, the `/api/titledb-image` route, the `cache_titledb_images`
  task) - there is now exactly one place artwork is downloaded to and exactly one
  place it's read from, for every page and every client alike.
- Scanning or re-identifying a file now also checks that its title's artwork is
  downloaded, instead of only picking it up on the next scheduled titledb refresh -
  a freshly-added game's cover used to stay hotlinked (or blank, until the next
  refresh) even with Local artworks on.

## [6.2.4.15]

- Fixed Sphaira's real native query failing GraphQL schema validation outright on
  this fork, even after it could reach `/api/graphql` and authenticate (6.2.4.11,
  6.2.4.13) - the query itself asked for fields the schema didn't have. Added:
  - `StringFilter.notIn` (`appId: {notIn: [...]}` etc.), the exclusion counterpart
    of the existing `in`.
  - `App.displayVersion` / `AppVersion.displayVersion` - the human-readable version
    string (e.g. `"1.2.0"`) a game's own Control NCA reports, as upstream exposes
    it. Always `null` on this fork for now: nothing here extracts it from a file's
    container yet, unlike upstream, but the field now exists so a client asking
    for it gets a clean `null` instead of a schema error.
  - `App.latestOwnedVersion` - the newest owned version behind an app, keyed the
    same way `versions` already is.
  - `Title.icon(size:)` / `Title.banner(size:)`, matching upstream's parametrized
    `Image`/`ImageSize` fields (`ORIGINAL`/`THUMB`/`CLIENT`/`SCREEN`) - selects
    whichever rendition Local artworks (6.2.4.12/6.2.4.14) has on disk, or the raw
    titledb hotlink at its native size when there's no local copy yet (or Local
    artworks is off). `screenshots(size:)` was deliberately not added: it wasn't
    in the failing query, and it would collide with this fork's existing flat
    `screenshots` field name.

## [6.2.4.14]

- Fixed the browser tab/navbar (and the Sphaira handshake's own `name` field)
  still saying plain "Ownfoil" on an install whose `settings.yaml` was carried
  over from upstream Ownfoil, or from an early build of this fork before its own
  blank-by-default shop name was introduced: that file already had the shop name
  saved as upstream's exact stock default ("Ownfoil"), which the usual
  missing-keys-only settings merge can never fix, since the key was never
  missing - only stale. It's now migrated once, automatically, to this fork's own
  default ("" - already rendered everywhere as "Ownfoil-Plus"); a shop
  deliberately renamed back to plain "Ownfoil" afterward is never touched again.
  The Basic Auth challenge on a private shop (the handshake, GraphQL) now also
  says "Ownfoil-Plus" in the realm, for the same reason.
- Local artworks (Settings) now downloads and stores all four artwork sizes
  (original, thumb, client, screen), same as upstream, instead of only the one
  rendition actually linked from GraphQL - the disk-usage table reports all four
  columns too. Serving is unchanged: the fork's schema still exposes one
  icon/banner/screenshot URL per title rather than several selectable sizes, so
  only the `client` rendition is ever linked - but every size is on disk, ready
  for the day that schema grows a selectable size, and the usage breakdown now
  matches the real shape upstream's own does.

## [6.2.4.13]

- Fixed the real bug behind "detects the shop but shows no games": once 6.2.4.11
  let a console get past the `OPTIONS /` handshake, every GraphQL query right after
  it still came back 401. `/api/graphql`'s own gate only ever checked the browser's
  login session cookie - never the Basic Auth header a console client (Sphaira,
  Tinfoil) sends instead, and never let a public shop's anonymous reads through
  either, even though every other shop-facing route (file downloads, the handshake
  itself) already does both. Confirmed against a real shop's own access log:
  `OPTIONS /` now 200s, but the following `POST /api/graphql` still 401'd for the
  same request. GraphQL now authenticates the same way those other routes do -
  session cookie or Basic Auth, and a public shop needs neither - while admin-only
  mutations stay gated exactly as before, independent of this fix.

## [6.2.4.12]

- Added "Local artworks" to Settings, ported from the real production shop: a
  "Download artwork locally" toggle and a collapsible disk-usage breakdown
  (icon/banner/screenshots, by stored rendition, with a running total and file
  count). Once enabled, each title's icon, banner and screenshots are downloaded
  once into a local, content-addressed store and served back from `/api/media/...`
  instead of hotlinked from Nintendo's own CDN - so a console reading them through
  the shop API (a native "Ownfoil" client, concretely Sphaira once 6.2.4.11's
  handshake fix lets it connect) never talks to Nintendo directly, and the fork's
  own web UI benefits the same way for free. A dead or slow source URL is retried
  on its own backoff schedule (up to 3 attempts) without failing the rest of that
  title's artwork, and never blocks the next titledb refresh from trying again.
  One serving rendition (`client`), since this fork's GraphQL schema already exposes a single icon/banner URL
  and screenshot list per title rather than several selectable sizes - so the
  substitution happens transparently inside the existing fields, with no schema
  change for any existing consumer. Known gap: unlike upstream, there is no
  automatic sweep of local files for titles removed from the library - disk usage
  only grows until a future release adds one; the disk-usage panel at least makes
  that visible.
- Fixed Settings so the duplicate tie-break controls ("prefer the larger file" /
  "prefer compressed vs. uncompressed on a tie") visually disable themselves when
  "Automatically resolve duplicate files" is off, matching the backend's own
  already-correct behavior (both are already inert server-side once auto-resolve
  is off - only the UI wasn't showing that).

## [6.2.4.11]

- Fixed the real bug behind Sphaira "detecting but not connecting" to a shop: `/`
  never answered the `OPTIONS` handshake Sphaira's native "Ownfoil" menu sends
  before anything else (server name, uid, protocol version, capabilities) - Flask
  silently auto-answered it with an empty 200, which Sphaira cannot parse, so it saw
  the server respond but never went on to call the GraphQL API. Confirmed against a
  real shop's own access log: only repeated `OPTIONS /` with no `POST
  /api/graphql` ever following, unlike a working upstream shop's log for the
  same console. `/` now answers this handshake itself (same shape as upstream's),
  gated the same way as every other shop endpoint - open on a public shop, Basic
  Auth with shop access otherwise.

## [6.2.4.10]

- Files admin page rebuilt again to match the real production Files page exactly:
  6 tiles (All files/Unidentified/Verification issues/Duplicates/Outdated
  updates/Pending, dropping the standalone "Not organized" tile), a search box +
  "+ Filter" dropdown + top/bottom pagination (replacing the filter-chip-only
  toolbar), and a "Console keys" status indicator next to the Unidentified/
  Verification panels.
- The previously-deferred "Outdated updates" and "Pending" tiles now have full,
  real functionality rather than placeholders:
  - **Outdated updates** lists, per title, every owned update file older than the
    newest owned version, with per-file size and a one-click bulk delete (files
    inside a multi-content bundle are never offered here, same guard the
    automatic "delete older updates" setting already honors).
  - **Pending** lists every file the automatic pipeline still owes work to
    (identify/verify/compress/organize) given the current Settings, so stuck or
    newly-scanned files are visible instead of silent.
- Every file row (and the Duplicates/Outdated groups) now has real
  Retry/Verify/Compress/Decompress/Delete actions, each backed by its own
  mutation and polling the task it starts so the row shows busy and surfaces a
  failure message instead of going quiet.
- New `outdatedUpdateGroups` and `pendingFiles` GraphQL queries and a
  `retryIdentification` mutation back the above; the `verificationStatus` file
  filter now accepts a list of statuses instead of one, so the "Verification
  issues" tile can match every broken-or-unverified status in a single query
  (the Stats page's own verification drill-down was updated for this too).

## [6.2.4.9]

- The Setup page is now fully translated to Spanish again (it had briefly gone
  English-only in the 6.2.4.8 rebuild), and the connection details that matter most -
  the server name, local/remote address, username and password shown in each card's
  table - are highlighted in pink again, like they were before that rebuild.

## [6.2.4.8]

- Setup page rebuilt to match upstream Ownfoil 2.5.0's current layout: Sphaira gets its
  own card first (native "Ownfoil" menu, discovery-aware instructions), and Tinfoil,
  Sphaira's older file-browser mode and CyberFoil moved into a collapsed "Legacy
  clients" section below it, instead of three equal tabs.
- Files admin page rebuilt to match upstream 2.5.0's layout and depth: tiles for
  All/Unidentified/Verification issues/Not organized/Duplicates, filter chips (format,
  verification, identified-by, compressed, organized, library), a search box, and a
  side detail drawer per file. Duplicate groups are now reviewed and resolved directly
  on this page (each copy's verification/compressed/organized state, a recommended
  copy to keep when it's safe to say, and a one-click "keep this copy" per file) -
  the Stats page's own duplicate-resolution feature still works exactly as before and
  both act on the same data.
  Left for a follow-up rather than rushed: the separate "Outdated updates" and
  "Pending" tiles/tabs, and per-file Verify/Compress/Decompress/Retry actions - these
  reach deep into the task pipeline and need their own pass.

## [6.2.4.7]

- New "Files" admin page: a flat, searchable and
  filterable (by library, format, verification status) list of every tracked file,
  with clickable tiles for All files / Unidentified / Verification issues / Not
  organized, and a delete action per file. Duplicate files keep being reviewed and
  resolved from the existing Stats page - this page's "Duplicate groups" tile links
  there instead of duplicating that feature with a second, less capable UI.
- Setup page's Sphaira instructions rewritten to match the client's current built-in
  "Ownfoil" menu (Menu -> Menus -> Ownfoil -> Discover local servers), replacing the
  old, outdated manual-mount workflow. Shows the "Discovery is enabled" banner and
  skips straight to "connect and discover" when LAN discovery (6.2.4.6) is on, falls
  back to manual add-server instructions when it's off.

## [6.2.4.6]

- A new, configurable Shop name (Settings > Shop): replaces "Ownfoil-Plus" in the
  navigation bar, the browser tab, and the app name when added to a phone's home
  screen, and is handed to connected clients. Leave it empty to keep the default.
- LAN discovery: a new "Services" admin page with a toggle so Sphaira and other
  compatible clients can find this shop on the local network automatically, with no
  address or port to type in on the console. Needs host networking in Docker to
  actually reach the LAN - see Install.md.
- Fixed a pre-existing bug where, on a server's very first boot (no `settings.yaml`
  yet), the in-memory default settings object could end up mutated in place instead
  of copied, which could leak one test/run's settings into another's initial
  defaults within the same process.

## [6.2.4.5]

- Clicking a row in the Stats page's "Libraries" table now opens a detail view of
  every title in that library - Base/Updates/DLC laid out the same way the Library
  page's List view does, Updates and DLC grouped into collapsible sections.
- A search box on all three of the Stats page's drill-down views (Libraries,
  Verification Status, App Types), to find a specific title or file in a long list
  without scrolling.
- Two new admin actions on each title in that new library detail view: clean a
  title's tracked database record without touching its file (for recovering a
  stuck or inconsistent entry), or delete the file from disk and its record
  together, for real. Both work on a single update/DLC on its own, or on a base
  game with the choice to sweep every update and DLC under it at the same time.
  Neither needs a settings toggle turned on first anymore - just admin access.
- Fixed the "App Types" drill-down (added in 6.2.4.4) opening to a broken, stuck
  modal that couldn't be closed without reloading the page.

## [6.2.4.4]

- Clicking a row in the Stats page's "App Types" table (Base/DLC/Update) now shows
  exactly which titles account for the gap between "Registered" and "Owned" - e.g.
  a title an update or DLC was scanned for, but the base game's own file never was.
- "Verify library now" is "Verify pending files" again - a quick, light action that
  only checks new or never-verified files, the same thing the automatic pipeline
  already does on its own.
- The "Danger zone" section is now "Clean Library", with a clearer explanation:
  it resets tracked file data so the library can be rediscovered from scratch, and
  never deletes anything from disk.

## [6.2.4.3]

- Card and Icon views now use the same local artwork cache the List view already
  did, instead of fetching covers straight from the remote catalogue.
- Clicking a game's cover in Card or Icon view now opens the same detailed info
  panel the List view's info button does.
- Release dates and file sizes in that info panel are now formatted properly
  (`24/06/2022`, `12.9 GiB`) instead of showing the catalogue's raw values.
- A short activity history on the Tasks page, showing the most recent completed
  operations (a scan, a verify pass, a titledb update, ...) - previously nothing
  was kept once a task finished.
- A pagination bar at the top of the Library page too, not just the bottom.
- The List view's per-game banner now shows behind the whole card, the way it did
  originally, instead of a shorter strip up top.
- "Verify library now" is now an explicit, confirmed action that re-checks every
  file, including already-verified ones - the automatic pipeline already picks up
  new or never-verified files on its own, so the button now does the one thing it
  couldn't before.
- Fixed a real data-loss risk: an unstable or not-yet-reconnected network share
  (or a drive still mounting at startup) could get files' tracked verification
  state wiped and treated as brand new once it came back, instead of being left
  alone until the drive was reliably back.

## [6.2.4.2]

- Users with shop access (not just admins) can now use the List view's download
  button, as long as an admin has turned it on in Settings.
- Card and Icon views now go through the same local artwork cache the List view
  already used, instead of fetching covers straight from the remote catalogue -
  faster repeat loads, and covers keep working even if that remote host is slow or
  unreachable.
- Clicking a game's cover in Card or Icon view opens the same rich info panel the
  List view's info button does - genre, players, rating, languages, file size, and
  screenshots.
- Release dates and file sizes in that info panel are now formatted properly
  (`24/06/2022`, `12.9 GiB`) instead of showing the catalogue's raw values.
- The "Updates" version-history popover in Card view now shows one entry per line
  instead of running them all together.
- A duplicate-file tie between a compressed and an uncompressed copy can now be
  resolved by that alone, separately from the existing "prefer the larger file"
  setting - useful since a compressed file is always going to be the smaller one.
- The same compressed/uncompressed preference is also available for the manual
  "resolve all by size" bulk action.
- The Duplicate Files section on the Stats page is now always visible, not just
  when there happens to be a duplicate to resolve.
- Fixed a real bug where dismissing a failed task that had its own failed children
  (e.g. after an unclean restart) silently failed instead of clearing the list.
- Fixed task progress and the Worker cards not updating during a very large backlog -
  the currently-running task could fall outside what the page was shown, so it
  looked stuck at 0% or idle even while actively working.

## [6.2.4.1]

- Editable game info: fix or fill in a title's name, developer, description, and
  other details by hand from the List view's info panel, when the catalogue is
  missing or wrong about them - it stays that way even after the catalogue updates,
  changing only the specific fields you set.
- A filter in the List view to quickly find titles that are complete, incomplete, or
  have a corrupt or repack file anywhere in them (base, update, or DLC).
- Colored badges in the README so each one is visually distinct at a glance.

## [6.2.4.0]

Initial release of this fork, bringing together everything built on top of
upstream Ownfoil:

- Full Spanish/English web interface, switchable anytime from the navbar.
- A List view showing every game with its updates and DLC in one place, including
  what's still missing from the library.
- Local caching of game artwork, so covers and banners keep working even if the
  remote image host is unreachable.
- Duplicate file detection and resolution - automatic when verification gives a
  clear, unambiguous answer (with a choice of preferring the larger file), and
  manual otherwise, one at a time or in bulk.
- A safety fix to the file organizer: a same-size collision at the target filename
  no longer gets silently deleted, in case it turns out to be a different (better
  or worse) file that merely happens to weigh the same.
- A direct "Verify library now" action on the Stats page.
- Settings export/import from the web UI.
- A dedicated Docker image, `estebankzl/ownfoil-plus`, published for
  `linux/amd64`, `linux/arm64`, `linux/arm/v7`, and `linux/arm/v6`.
