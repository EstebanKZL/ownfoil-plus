# Using Ownfoil-Plus

Open `http://<server address>:8465` in a browser: `http://localhost:8465` on the same
computer, or something like `http://192.168.1.100:8465` from another device at home.

- [First steps](#first-steps) and [console keys](#console-keys)
- [The pages](#the-web-ui): what each one does
- [The consoles](#clients): Tinfoil, Sphaira and CyberFoil
- [Every setting](#settings-reference), in the order of the Settings page

# First steps

1. Go to `Admin` → `Settings` and __create an admin user__. Until you do, there is no sign-in and anyone who reaches the page can change your shop.
2. Upload your [console keys](#console-keys) under `Titles`, so files are identified whatever their name.
3. If your library is large, set the [workers](#workers) first: identifying goes faster.
4. Add your games folders under `Library` → `Paths`. Each one is scanned as soon as you add it.
5. Open the `Setup` page and configure your console with the values it shows.

The organizer and compression are off until you turn them on, so your files aren't touched unexpectedly.

# Console keys

Console keys are dumped from your own Nintendo Switch. With them, Ownfoil-Plus reads what each file really holds, whatever it is called.

Upload your `prod.keys` (any `.keys` or `.txt` file with the same content) in `Settings` → `Titles` and press `Submit`. Every master key revision is checked, and you are told if one is missing or wrong: the games released after a missing revision can't be identified.

Without keys, only the file name is read, and it __must contain `[TITLEID][vVERSION]`__. These need valid keys:

* identifying files not named `[TITLEID][vVERSION]`
* [file verification](#file-verification)
* [file compression](#file-compression), and combining and splitting

[NUP files](#nup-files) are the exception: they are read and checked without keys.

# The Web UI

The top bar links every page: `Library`, `Upcoming`, `Sagas` and `Setup` for whoever has shop access; `Saves` for whoever keeps saves; and for admins `Files` (with how many files aren't identified), `Tasks` (with how many are running), `Stats` and the `Admin` menu (Dashboard, Settings, Services). On a phone, admins get a bar at the bottom, with the rest under `More`.

## Library view

Your whole library, as cards, a compact grid or a list.

- **Four tiles** at the top: games, pending updates, missing DLC, and games up to date with their share. Click one to see its games.
- **The toolbar**: search by name or title ID; sort by name, release date, region, size, date added, ID or folder, in either direction; the view; and `Filters`.
- **The console**: `Both`, `Switch` or `Switch 2`, each with how many games it gives.
- **Games per page**: 10 to 100, beside the page numbers, rounded so every row is full at your window's width. Cards shows up to four a row; Compact shows more, smaller ones.

**Each card** is one game: its cover, the file's format at the bottom left, an orange arrow at the bottom right if an update is pending, then its name, publisher and year, title ID and DLC (*DLC 3/10*, or *No DLC*). A game you only have DLC or an update of shows in gray, with *Base game missing*. On a narrow card the state badges show just their icon. The cover or the name opens the game's page.

**What counts as missing**: a DLC you have no version of (one with a newer version is a pending update). A DLC announced for a later date doesn't count until that day, and neither does a [language pack in a language you don't use](#what-the-web-shows).

**Filters** work the same in every view, and the button is highlighted while one is on:

| Filter | Shows |
| --- | --- |
| Ownership, Updates, DLC | Owned or missing; up to date or not; complete or not |
| Folder | Games with a file in any of the folders ticked. Only with two or more library folders; shows their names, never their paths |
| File check | Games with a file in any of the groups ticked: `Valid` (fully checked, or its signature), `Modified` (modified or a repack), `Damaged` (corrupt or a failed signature) or `Not checked`. For admins and collaborators, with the verification marks on |
| Publisher | Games of the publishers ticked. Type to narrow the list; `Choose the ones found` ticks them all. A game page's publisher is a link to this filter |
| Favourites | Only your starred games. The star is at the top right of a cover, or on the game's page; each user has their own |

Sort, view, filters and page size are remembered in each browser; the search starts empty each time. The browser's Back from a game returns to the same page of the list and the same spot. `Clear filters` resets everything.

## Game page

Open it from a card, a name in the list, or a search. A DLC opens its game's page at that DLC.

- **At the top**: the cover, whether you have the game and it is up to date and complete, its publisher and year, and the buttons.
- **Files** (with [web downloads](#what-the-web-shows) on, for users with shop access): every file of the game, with its size and verification, to download one by one or with `Download all`. Admins and collaborators see the files' names and can copy their full path; everyone else sees what each file holds.
- **The details**: title ID, release date, region, languages, genre, players, rating, size, your version and the latest. What the catalogue doesn't know isn't shown.
- **The sections**: description, screenshots, updates and DLC, the ones you have and the ones missing. Each update says the firmware it needs, from TitleDB or read from your own file. A DLC still to come says *Out on* and its date.

**Edit metadata** (admins) corrects the name, developer, publisher, release date or description. An empty field keeps the catalogue's value; `Back to the catalogue data` undoes your changes.

It also changes the **cover**: `Search the eShop` looks in the European eShop, `Choose an image` takes one from your computer, and Ctrl+V pastes one (`Search the web` opens an image search for what the eShop doesn't have). Drag the image and zoom with the wheel, the slider or + and −; `Fit whole` and `Reset` help, and `Crop` adjusts the cover you already have. It is kept on your server when you press `Save`, and `Use the original` brings back the catalogue's.

A game with no cover in the catalogue shows the **icon its own file carries**: a NUP has it inside, and the other formats need the console keys.

## Upcoming releases

The games coming to the eShop, by month, for Switch and Switch 2. The heart adds one to your wishlist (each user has their own), `For you` gathers your wishlist and the next games of your sagas, and `Just released` holds the last 30 days. It comes from TitleDB, refreshed as set in the [Scheduler](#scheduler).

## Sagas

The series you have games of, with a search and the `To complete` and `Complete` tabs. Each card says how many you have (*4 of 6*) and shows the covers, the missing ones in gray; `View the saga` lists the ones you have, the ones you miss and the ones to come.

The series come from [Wikidata](https://www.wikidata.org): the server asks after a TitleDB refresh, at most once a week, and keeps the answer in `data/series.json`.

- A crossover counts only in the series its name carries: Fire Emblem Warriors is in Fire Emblem, not in Dynasty Warriors.
- A game listed twice under the same name (another region or edition) counts once.
- A series whose games are all in a bigger one isn't listed apart: Pokémon Legends is inside Pokémon.

`Upcoming` and `Sagas` are open to whoever can see the Library.

## Nintendo Switch 2

Switch 2 games (their title IDs start with `04`) carry a `Switch 2` mark. `Settings > Library > I have a Nintendo Switch 2`, off by default, also shows in Sagas the Switch 2 games you don't have. The ones you have always show.

## Saves page

For users with the `Backup` permission: the save backups JKSV uploaded to your [save vault](#save-vault), one row per game, newest first. Click a backup to download it; its bin deletes it. You can only delete your own, even as an admin. A notice at the top says how many backups of each game are kept, and for how many games.

## Setup page

How to configure Tinfoil, Sphaira and CyberFoil on your console, with your own address and port already filled in and the menu path in each app. `Local Access` is for a console on the same network as the server; `Remote Access` is for over the internet, and uses the `Shop URL` from the [Shop](#shop) settings.

## My account

For every signed-in user (the person icon, top right):

- your console's firmware, so games and updates that need a newer one are marked;
- whether the List view shows each game's background image, and whether the verification marks show;
- your profile picture: an avatar from the gallery, or your own image (PNG, JPEG, WebP or GIF, up to 5 MB), kept in `data/avatars/`;
- your email and password, the [server's news by email](#notifications), and your [save vault](#save-vault).

## Theme, style and search

**The sun/moon icon** sets the mode - light, dark (the default) or automatic, following your device - and the style: `Joy-Con` (cyan and red, the default), `Ownfoil-Plus` (cyan) or `Neon` (red). Each browser remembers its own. The admin chooses everyone's starting style in [Appearance](#appearance); `Use the server's style` goes back to it.

**Search** from any page with `Ctrl+K` (`Cmd+K` on a Mac), `/` or the magnifier: games by name or title ID, pages, and, for admins and collaborators, files and users. The arrow keys move through the results and `Enter` opens one. You only see what your account can open.

## Language

The language menu follows your browser by default (English if it isn't one of ours) or stays on the one you pick: English, Español, Français, Deutsch, Italiano, Português, Nederlands, Русский, 日本語, 한국어 or 简体中文. [Notifications](#notifications) have their own language.

## Installing as an app

Press `Install app` in the top bar, or use the browser's own menu (`Install app` / `Add to Home Screen`), to get the web UI with its own icon and window. Pages open faster, and if the server is down you get a clear message. The library, downloads and uploads always come live from the server.

Browsers only allow it over **HTTPS** (see [Remote access and HTTPS](./Install.md#remote-access-and-https)) or on `localhost`. On a plain `http://192.168.x.x` address the button doesn't show, and the site works as a normal page.

# Admin pages

For admins. Collaborators see them too, but can only upload games.

## Dashboard

- **What needs attention**, each with a link to fix it: missing keys, an unreachable library, low disk space, corrupt or unidentified files, duplicates, failed tasks, no backups yet.
- **The figures**: games, how many are complete and up to date, files and size, downloads this week, tasks.
- **Storage**: a bar per library, amber below 15 % free and red below 5 %.
- **The lists**: files added lately, every user's uploaded saves, and the latest downloads.

**Upload files**, beside `Storage`: pick the library (each shows its free space) and drop `nsp`, `nsz`, `xci`, `xcz` or `nup` files. They go up one at a time, and can be paused, resumed or cancelled.

- If the connection drops or the server restarts, choose the same file again and it continues. Unfinished uploads are removed after 7 days without activity.
- An unfinished upload belongs to whoever started it: nobody else can add to it or cancel it.
- It is a hidden `.part` file until it is complete; then it is identified like any other.
- A file whose name is already in the library is refused.

## Files page

Every file of the library: search, filter and act on it (retry its identification, verify, compress, decompress, delete). The tiles at the top open:

| Tile | Shows |
| --- | --- |
| Unidentified | Files that matched nothing in the catalogue |
| Verification | Files that failed their check, or not checked yet |
| Duplicates | Content you have more than once, with the copy recommended and why |
| Outdated updates | Updates older than one you also have. `Keep this update` saves one for good |
| Language packs you don't use | DLC in languages [you didn't choose](#what-the-web-shows). None is selected at first; `Keep this DLC` saves one for good. Files holding several contents are never listed |
| Pending | Files still to be processed with your current settings |

### Compress / Decompress and Combine / Split (Files)

Two more tiles, with buttons for admins only. Both need the console keys, and show the settings they follow: the compression level and whether the originals are deleted (see [File compression](#file-compression)).

- **Compress / Decompress**: tick files, or a game to tick all of its own, and press `Compress` (NSP to NSZ, XCI to XCZ) or `Decompress`. Each file is converted in its own folder.
- **Combine**: joins a game's separate NSP/NSZ files - the base, the **latest** update and every DLC - into one file next to the base, `Game name [TitleID].nsp` (`.nsz` if a part was compressed). Older updates and delta fragments are left out.
- **Split**: the opposite, one file per content, `Name [ID][vVersion].nsp`.

Combining and splitting don't recompress anything, and don't take XCI or NUP files. Every new file is checked before its original goes. If the disk fills up, the task says which folder and how much is free; Combine and Split check the room before they start.

## Tasks page

Everything done in the background, live: what is queued, running, scheduled for later, and failed. Failed tasks stay until you dismiss them. It also shows what each [worker](#workers) is doing, which helps decide whether you need more.

## Stats page

- Games, files, total size and unidentified files.
- The space each format takes, and each library with its games, files and free space (click one for its games).
- How much is verified, with the files in each state.
- How much you have of each kind of content, and the ten largest files.
- **Downloads** over the last 7, 30, 90 or 365 days: a chart per day, the most downloaded games, counts per user and client, and the latest 50 with who and from which address.

A file taken again by the same address within a minute counts once. The download history is kept for good, even after the file is deleted, until you clear it there; each file's own counter stays.

## Services

Each service with a switch and a link to its settings: user registration, the store, the public shop, the file watcher, maintenance and backups, notifications, the save vault and LAN discovery. With the store off, the consoles are told the shop is closed, and the web library keeps working.

## Settings page

One page with a card per topic and an index beside it (a row under the top bar on phones). An ⓘ holds a longer explanation: hover or tap it. Long lists - users, paths, backups, artwork - open from their `View ... (n)` button. The address follows the section, so `/admin/settings#Notifications` opens right there.

# Clients

Ownfoil-Plus supports multiple clients to install content on your Nintendo Switch. They can be enabled and disabled individually in the [Shop](#client-access) settings.

## [Tinfoil:](https://tinfoil.io/Download)

- `HTTP` / `HTTPS` protocol support
- User authentication
- Shop browsing with icons and banners
- [Content filtering](#content-filters) (games, updates, DLC, multi-content) based on URL
- New games, DLC, Updates, Recommended and XCI sections
- Compressed content (NSZ and XCZ) support
- Encrypted shop support
- Client side Host verification for secure connections
- Tinfoil shop customization

## [Sphaira:](https://github.com/ITotalJustice/sphaira)

- `HTTP` / `HTTPS` protocol support
- User authentication
- Directory-based file browsing
- [Content filtering](#content-filters) (games, updates, DLC, multi-content) based on URL
- Compressed content (NSZ and XCZ) support

Sphaira browses your shop as a folder tree rather than a shop listing, so what you see is the layout of your library on disk. Opening a file shows a preview of its content, to actually install it press `Options` → `Install`.

Sphaira identifies itself in its requests since version `1.0.6`, which Ownfoil-Plus needs to serve the shop. Be sure to use an up to date version if encountering issues.

## [CyberFoil:](https://github.com/luketanti/CyberFoil)

- `HTTP` / `HTTPS` protocol support
- User authentication
- Shop browsing with icons and Sections (Updates, DLC)
- Compressed content (NSZ and XCZ) support
- Client side Host verification for secure connections
- Custom welcome message (MOTD)

> [!TIP]
> Check the `Setup` page in the Web UI for specific instructions on configuring each app, using local or remote access.

## Content filters

Adding a path to the shop URL configured in your client filters what it serves:

| Path | What you get |
| --- | --- |
| `/` | Everything, including files Ownfoil-Plus could not identify |
| `/base` | Games only |
| `/update` | Updates only |
| `/dlc` | DLC only |
| `/multi` | Files containing more than one content, typically an `xci` bundling a game with its update and DLC |

This is how you get several shops out of one Ownfoil-Plus: add one entry per filter in your client and you can browse your updates without scrolling past every game you own.

Note that only the unfiltered shop shows unidentified files. If a file shows up in the root shop but in none of the filters, it was not identified.

# NUP files

A NUP (`.nup`) holds a decrypted game, its updates and its DLC in one file. Ownfoil-Plus reads it without console keys: it shows as one file holding each part (in the game page's *Files* dialog), it is verified by checking every file inside against its SHA-256, Organize moves it as one file (with the multi-content template when it holds more than one part), and a NUP and an NSP or XCI of the same game are both kept - they are never duplicates of each other, nor outdated updates to remove (an update held only by a NUP never makes an update NSP obsolete).

Checking a NUP also looks at the metadata no hash covers - a build ID that isn't 32 bytes, text that isn't UTF-8, names or icons by language that run past their record - and a NUP whose table of contents is hostile (names longer than a console takes, folders sharing their children) is refused. Metadata whose types an early packer counted from 0 is read one up, as the format means it; the file is never rewritten. A game rebuilt with its update inside (hacBrewPackLZ) counts as up to date.

NUP files are never listed to consoles: Tinfoil, Sphaira and CyberFoil can't install them. They stay in the web library, to download from the browser.

# Settings reference

In the same order as the `Settings` page.

## Authentication

Ownfoil-Plus requires an `admin` user to be created to enable authentication for your Shop. Create the first one here, it will have admin rights, then you can add more users to your shop the same way. A new user starts with `Shop` and `Backup` checked and `Admin` unchecked - the same for accounts people make themselves, with the form or Google.

The user list shows each user's picture, name and email, a column per permission and the edit and delete buttons, ten per page; the search box finds users by name or email.

Each user has up to four permissions:

| Permission | Grants |
| --- | --- |
| `Shop` | Access to the shop from a client, to file downloads, and to the library page. |
| `Admin` | Access to the `Settings` and `Tasks` pages and everything that changes the configuration. Admins get the other permissions automatically. |
| `Collaborator` | Sees every admin page - Dashboard, Files, Tasks, Statistics, Services, Settings - and may upload games, but changes nothing else: no settings, services, deleting, cleaning the database, compressing or verifying. Settings come without their secrets (tokens, passwords, webhook addresses), and backups and the settings export stay with admins. Like admins, they download every uploaded save from the Dashboard's *Uploaded saves*. An admin is never also a collaborator. |
| `Backup` | The save vault: JKSV uploads and the Saves page (see [Save vault](#save-vault)). |

You can also create users from [environment variables](./Install.md#environment-variables) at startup, which is handy to avoid ever running an instance without an admin.

## User registration

People can make their own accounts when an admin turns on `Allow public registration`. New accounts browse and download games and set up Tinfoil and Sphaira (shop access) - never the administration or the saves.

- **With the form** (`Create an account` on the sign-in page): user name, email and password. The account works once its email is verified from the link we send (it lasts a day, once); until then it can't sign in, on the web or from the console. An email nobody verified blocks no one: whoever owns it can still sign up with it. Signing up with an email that an account already uses answers the same and emails that account's owner. Needs email set up: [how](./Install.md#public-registration-email-smtp-and-google-sign-in).
- **With Google** (`Sign in with Google`): makes the account with the Google email, already verified, and a user name taken from it. It also signs into an existing account with that same **verified** email. An account made with Google sets a password in My account to use Tinfoil and Sphaira.
- **Forgot your password?** sends a link that works for an hour, once.

| Setting | Default | What it does |
|---|---|---|
| `Allow public registration` | Off | Off: nobody makes accounts, with the form or with Google. |
| `Server's public address` | - | Where links in emails point, such as `https://shop.example.com`. Needed for account emails: empty, signing up with the form and password resets are off (never the address a request came in on, which anyone can forge). |

The section also shows whether email and Google are set up, and sends a test email. Existing accounts don't change: they can add an email in My account to use Google and password resets.

## Library

Where your games are, and what Ownfoil-Plus does with them by itself.

Every file goes through the same pipeline, in order: it is __identified__ (what game, which version, base/update/DLC it contains), __verified__, __organized__, then __compressed__. A step that is disabled or already done is skipped, so a settled library does nothing at all. This is why enabling compression on an existing library starts compressing everything.

### Paths

Add the directories containing your content here. The path has to already exist on the machine running Ownfoil-Plus: with Docker that means the path *inside* the container, so `/games`, not the path on your NAS.

Ownfoil-Plus scans a path as soon as you add it, looking for `nsp`, `nsz`, `xci`, `xcz` and `nup` files. The arrows button on a row rescans that one path, and `Scan library` rescans all of them. If enabled, the file watcher below detects changes automatically.

### File watcher

| Setting | Default | Description |
| --- | --- | --- |
| `Enable file watcher` | enabled | Watch your library paths for changes. |
| `Polling interval` | `60` seconds | How often network paths, and local ones over the system's limit, are checked. |

Files moved, renamed, added or removed are reflected directly in your library, without a scan.

Local directories are watched through the operating system, which notifies Ownfoil-Plus the moment something changes and costs nothing while idle; the polling interval is not used for them. Network filesystems (NFS, SMB, a mapped Windows drive) cannot do that, so they are checked at the interval you set instead, which is why a change on a NAS takes up to one interval to show up. Lower it if you want your library to react faster, at the cost of walking the whole tree more often.

Linux limits how many folders can be watched. If a library goes over it, the log says so and that library is checked at the interval too. To have instant changes back, raise `fs.inotify.max_user_watches` on the host (with Docker, on the machine that runs it) and restart.

### What the web shows

| Setting | Default | Description |
| --- | --- | --- |
| `Show game background image in Library list view` | enabled | Each game's artwork behind its row in the List view. Each user can choose otherwise in My account. |
| `Show the verification marks (valid, repack, corrupt)` | enabled | The icon beside each file on a game's page and in the List view. Each user can choose otherwise in My account. |
| `Enable downloads from the Library page` | disabled | Lets anyone with shop access download files from the browser. |
| `I have a Nintendo Switch 2` | disabled | Also shows in Sagas the Switch 2 games you don't have (see [Nintendo Switch 2](#nintendo-switch-2)). |
| `Languages of language packs and commentary` | none | The languages you use. A DLC that is a language pack, voice-over pack or commentary in another language (read from its name: it must say it is such a pack and name one language) no longer counts as missing - in the complete filter, the cards' DLC count, the missing-DLC tile and the game page, which lists it as *Other language*. None chosen: every DLC counts. |

### Duplicates and old updates

| Setting | Default | Description |
| --- | --- | --- |
| `Delete older updates` | disabled | Deletes older update files when a newer version of the same update is in your library. An older update marked *Keep* on its game's page (or with *Keep this update* in *Files > Outdated updates*) is never deleted - for the cheats that only work with that version, say. |
| `Automatically resolve duplicate files` | disabled | When every copy of the same content has been fully verified, keeps the healthiest - valid, then repack, then corrupt - and deletes the rest. With a copy still unverified, or no clear best one, nothing is deleted: you choose in `Files > Duplicates`. |
| `On a tie, prefer multi-content files` | disabled | Only with the one above, among copies with the same result. Checked first. |
| `On a tie between a compressed and an uncompressed copy` | no preference | The same, to keep the compressed or the uncompressed one. Checked second. |
| `On a tie, prefer the larger file` | disabled | The same, to keep the larger one. Checked last. |

### File verification

| Setting | Default | Description |
| --- | --- | --- |
| `Verify files` | enabled | Check that your files are original and intact. |
| Depth | `Full hash` | `Signature only` or `Full hash`. |

`Signature only` checks that the file decrypts and that every content header is signed by Nintendo. It is near instant, and it catches a file that isn't what it claims to be. `Full hash` also reads every byte and compares it against the hash the file itself declares, which is the only way to catch actual corruption.

Files are verified in the background once identified. Each one ends up as:
- `valid`: original content from Nintendo, intact.
- `repack`: content has been modified, but metadata has been updated to allow integrity verification and it matches.
- `modified`: content has been modified but integrity metadata has not been updated.
- `corrupt`: the integrity of the content cannot be verified.

A `corrupt` file should be deleted or replaced, as installation will fail, but anything else should be fine to keep.

Verification is disabled entirely, with the controls greyed out, when no valid [console keys](#console-keys) are loaded.

### File compression

| Setting | Default | Description |
| --- | --- | --- |
| `Compress files` | disabled | Compress files after they are added and organized. |
| `Compression level` | `18` | zstandard level, `1` to `22`. Higher is smaller but slower. |
| `Delete the originals` | enabled | Files > Compress / Decompress and Combine / Split: each original is deleted once its new file is verified. Disabled, both stay and the next scan handles them as your duplicate settings say. |

Compression converts `nsp` to `nsz` and `xci` to `xcz`, which saves storage space depending on the game. Both formats install fine on all supported clients.

The compressed file is written next to the original, then every piece of content inside it is decompressed again and hashed, and compared against the same content in the source file. The original is only deleted once every one of them matches. If anything fails the original is left exactly where it was and the incomplete output is removed. A file that [verification](#file-verification) found to be corrupt is not compressed.

> [!TIP]
> Compression needs valid [console keys](#console-keys).

<details>
<summary>Advanced compression options</summary>

| Setting | Default | Description |
| --- | --- | --- |
| `Long-distance mode` | disabled | Better ratio on large files, at a higher memory use. |
| `Compression mode` | `auto` | `solid` gives the best ratio, `block` allows random reads so a file can be streamed or mounted without decompressing it fully. `auto` uses solid for `nsp` and block for `xci`. |
| `Block size exponent` | `20` | Block size is `2^x`, from `14` to `32`. `20` is 1 MB. Only used in block mode. |
| `Threads per file` | `0` | Threads a single compression uses, `0` picks automatically: the machine's threads shared among the compressions running at once, at least 3 each. |

`Threads per file` multiplies with the number of tasks running at once, so a high value combined with several [I/O tasks](#workers) will oversubscribe your CPU.

</details>

### Organizer

| Setting | Default | Description |
| --- | --- | --- |
| `Enable organizer` | disabled | Move identified files into the paths built from the templates below. |
| `Remove empty folders` | disabled | Remove folders left empty after files are moved out of them. |
| `Windows compatible filenames` | disabled | Use filenames a Windows system can read. |
| `Clean names` | disabled | Leaves out ™, ®, ©, `+`, colons and slashes from game names. |
| `Naming language` | same as the library | Names files in another language than the web shows: in English, say, to avoid accents. |
| `Take NFO, SFV and proof files along` | enabled | A file named as the game (`game.nfo` next to `game.nsp`) takes its new name, and a folder left holding only notes, checksums, images and a `Proof` folder (as a release comes) hands them all over - `.par2` recovery data included, so it is left empty. A name already taken where it would go stays where it is. |

Once a file is identified, the organizer renders the matching template, and moves the file there if it isn't already. Paths are relative to the library path the file is in, and the extension is added automatically.

By default, file names are sanitized based on the system running Ownfoil-Plus, for compatible characters. If Ownfoil-Plus is running on a Linux server but you are accessing your library on Windows (with an SMB or NFS mount), you can force the organizer to comply with file names that will render correctly in Windows.

#### Templates

| Template | Default |
| --- | --- |
| `Base template` | `{titleName}/{titleName} [{appId}][v{appVersion}]` |
| `Update template` | `{titleName}/{titleName} [{appId}][v{appVersion}]` |
| `DLC template` | `{titleName}/{appName} [{appId}][v{appVersion}]` |
| `Multi-content template` | `{titleName}/{titleName} [{titleId}]` |

Available in every template:

| Attribute | Description |
| --- | --- |
| `{extension}` | File extension, e.g. `nsp`, `nsz` |
| `{titleId}` | Title ID of the game |
| `{titleName}` | Name of the game title |

Available in every template too - in the multi-content one, for a file holding the base game, its update and DLC together, they are the base game's id and name and the newest version it holds:

| Attribute | Description |
| --- | --- |
| `{appId}` | Application ID |
| `{appVersion}` | Application version |
| `{patchLevel}` | Patch level |
| `{appName}` | Name of the application, the title or the DLC name |
| `{packageContents}` | What the file holds, counted, games first: `1G+1U+5D` (a part it lacks is left out: `1G+1U`); `{packageCounts}` is the same |
| `{packageNames}` | What it holds by name: `Base`, `Update`, `DLC`, `Base + Update`, `Base + Update + DLC`... |
| `{sizeGb}` / `{sizeMb}` | The file's size, e.g. `3.23` (GB) or `3307` (MB) |
| `{languages}` | The game's languages as game sets write them, English first: `En,Ja,Fr` (empty when the catalogue doesn't know them) |

For example, a multi-content template `{titleName}/{titleName} [{titleId}][{packageContents}] [{sizeGb} GB]` names a bundle `Nintendo Switch 2 Welcome Tour [04...][1G+1U] [3.23 GB].nup` (with `{packageNames}`, `[Base + Update]`) - the extension is the file's own (nsp, nsz, xci, xcz or nup). The size is the one when the file is organized: compressing it later doesn't rename it.

On a disk that doesn't tell upper and lower case apart (Windows, macOS, most NAS shares), a file or folder whose name only changes its case - `zelda` to `Zelda` - is renamed in place, never given a `(2)` copy, and the change doesn't come back on the next run.

> [!CAUTION]
> Make sure the templates contain `[{appId}][v{appVersion}]` for Tinfoil to recognize the apps.

#### Earlier organizes

The last 10 times Organize moved files are kept under *Settings > Library > Earlier organizes* - a library pass, the new files of a scan or a file organized on its own each make one, with the game files and their companions (NFO, SFV, proof images) they moved. *Undo* shows first what goes back and what is skipped, and why (no longer where Organize left it, its earlier name taken, moved again since); confirmed, it puts the files back to the names and folders they had, newest first, as a task. Nothing is ever written over. The files stay marked as organized, so Organize leaves them there until the templates change.

## Titles

| Setting | Default | Description |
| --- | --- | --- |
| `Library Region` | `US` | Region of the catalogue. |
| `Library Language` | `en` | Language of the games' names and descriptions. |

This is the region and language of your shop, and for now it is the same for all users. It matches the names, descriptions and artwork for identified files. Changing it re-downloads titledb and, if the organizer is on, renames your files to match the new names.

The available languages depend on the region you pick.

`Console Keys file` is where you upload your keys - see [Console keys](#console-keys). Below it, `Master key revisions` says up to which firmware the keys open games (the newest revision they hold), and names any revision that is missing or that doesn't agree with the others - damaged, or mixed in from another dump.

## Local artworks

Downloads covers, banners and screenshots to your server and serves them from there, so neither the web nor your consoles connect to Nintendo's servers for them, and they keep showing if those servers are down. On by default (`Download artwork locally`). `View disk usage` says how much they take.

## Shop

| Setting | Default | Description |
| --- | --- | --- |
| `Shop URL` | empty | The hostname your shop is reachable at from the internet, e.g. `shop.domain.tld`. |
| `Public shop` | disabled | Serve the shop to clients without authentication. |
| `Message of the day` | `Welcome to your own shop!` | Message presented in clients after successfully loading your shop. |

The MOTD is shown by Tinfoil and CyberFoil. Sphaira browses files and does not display it.

Setting `Shop URL` lets Ownfoil-Plus tell the client which address the shop is supposed to be served from, and the client refuses to load it from anywhere else. That is what stops someone who got hold of your URL and credentials from rebroadcasting your shop as their own.

It only works on secure requests: if your reverse proxy still answers on plain `http`, or doesn't send `X-Forwarded-Proto`, none of this applies and your shop is unprotected. See [Remote access and HTTPS](./Install.md#remote-access-and-https).

### Client access

| Setting | Default | Description |
| --- | --- | --- |
| `Tinfoil` → `Enabled` | enabled | Allow Tinfoil to access the shop. |
| `Tinfoil` → `Encrypt shop` | enabled | Serve the shop listing encrypted. |
| `Sphaira` → `Enabled` | enabled | Allow Sphaira to access the shop. |
| `CyberFoil` → `Enabled` | enabled | Allow CyberFoil to access the shop. |

Disabling a client makes Ownfoil-Plus refuse it with a message.

`Encrypt shop` compresses and encrypts the shop listing in a way only a real Tinfoil build can read, so only a Tinfoil client will be able to inspect the shop's content. It is only useful if Tinfoil is the only client enabled: the others can't read an encrypted shop, so they are served the same content in clear.

## Server network

`LAN discovery` lets Sphaira and other compatible clients find the shop on your network with no address to type in. It answers on UDP port `8465`, which has to be reachable on the LAN: in Docker the container must use the host's network (`network_mode: host`), and on Windows the firewall must allow the app on private networks. Its switch here is the same as its card in [Services](#services).

## Scheduler

| Setting | Default | Description |
| --- | --- | --- |
| `TitleDB update interval` | `12h` | How often to refresh titledb and re-process your library. |

The interval is a number followed by a unit: `s`, `m`, `h` or `d`, so `30m`, `2h` and `1d` are all valid. Set it to `0` to disable the periodic run entirely.

TitleDB is updated upstream once per day, this scheduled task will sync your local reference and add the new titles, updates and DLCs. Libraries will be re-processed after the update, for example to identify files to titles that were not available before.

A game's DLC are every DLC the catalogue lists for it (a DLC's title ID is its game's plus `0x1000` and an index), not only the ones whose technical data was dumped - a game is `Complete` only with all of them. Update versions come from the TitleDB release and, since its source can go weeks without changes, also from [borntohonk/titledb](https://github.com/borntohonk/titledb) and [nx-versions](https://github.com/16BitWonder/nx-versions): the server downloads them from `raw.githubusercontent.com` with each refresh, only when they changed, and keeps the last good copy in `data/titledb/extra/` if they can't be reached. The first refresh after adding these doesn't announce what they add as new.

## Maintenance & backups

A daily window, off by default, that runs at the chosen time (the server's local time):

| Setting | Default | Description |
| --- | --- | --- |
| `Time` | `04:00` | When the window runs each day. |
| `Back up ...` | on | Saves the database, settings and console keys as a zip in `config/backups/`. |
| `Backups to keep` | `7` | Older backups beyond this count are deleted. |
| `Scan the libraries` | on | Finds new or missing files and processes what's pending. |
| `Delete superseded updates` | off | Removes update files older than one you also have. |
| `Re-verify every file` | `Never` | `Sundays only` or `Every day`: re-checks every file in full, to catch damage after it was added. Slow on big libraries. |

`Back up now` makes a backup on demand, and the list below it downloads or deletes any of them.

To restore a backup: stop Ownfoil-Plus, extract the zip into your `config/` folder (it replaces `ownfoil.db`, `settings.yaml` and `keys.txt`), then start it again. TitleDB and artwork aren't in the backup; they're downloaded again automatically.

## Save vault

JKSV, the console's save manager, can upload its save backups to Ownfoil-Plus over WebDAV, at `/dav/` on the same address and port as the web UI. Off by default: an admin turns it on in Services (or here).

Each user has their own space: nobody sees or downloads anyone else's backups, from the console or the web; admins and collaborators download every upload from the Dashboard's *Uploaded saves*. The vault is for users with the `Backup` permission and admins.

| Setting | Default | What it does |
|---|---|---|
| `Turn on the save vault` | Off | Lets JKSV in, for everyone. |
| `Backups kept per game` | All | 2, 5, 10, 20 or 50 delete the oldest backups of a game beyond that. |
| `Games with saves per user` | All | 10 to 50: how many different games each user may keep saves of. Counts games, not their copies: at the limit, saves of a new game are refused until the user deletes every save of another one (that game then leaves the Saves page). Nothing is deleted to make room. |
| `Admins can keep saves` | On | Admins may use the vault: JKSV signs in, the Saves page and the vault in My account show. |
| `Users who aren't admins can keep saves` | On | The same for users with the `Backup` permission. |

To set up a console, each user goes to **My account > Save vault**: saves a vault password (at least 10 characters, kept hashed; not the web password), checks the server's address (the one the console reaches on your network, not `localhost`), downloads `webdav.json` and copies it to the SD card as `sdmc:/config/JKSV/webdav.json`. JKSV signs in with the web user name and that vault password, and then says WebDAV is ready.

The backups are kept in `data/saves/users/<user id>/JKSV/<game>/`. Backups from before 6.2.5.49 (one shared space, `data/saves/JKSV/`) move to the first admin's space. The vault only takes ZIP backups inside the JKSV folder: nothing else can be uploaded, moved or deleted there, an upload must leave 512 MB free on the disk, and wrong passwords are locked out like the web login. A new backup can be notified, with whose it is (Notifications > `JKSV uploads a save backup to the vault`).

## Notifications

Get a message when something happens in the library. Off by default: turn on `Enable notifications`, at least one channel, and use `Send test` to check it.

| Event | Sent when |
| --- | --- |
| Added to the library | A game, update or DLC file is identified for the first time. |
| New updates/DLC available | A TitleDB refresh finds a new update or DLC for a game whose base is in your library. |
| Corrupt files found | Verification marks a file as corrupt (not repacks or modified files). |
| Failed tasks | A background task fails. |

Events are grouped: everything that happens within 20 seconds of the first event goes out as one message per event type, listing up to 15 items. Messages are written in the `Message language` chosen in this section.

| Channel | What you need |
| --- | --- |
| Discord | A channel webhook URL: channel settings → Integrations → Webhooks. |
| Telegram | A bot token from [@BotFather](https://t.me/BotFather) and your chat ID (send the bot a message first). |
| ntfy | A server (`https://ntfy.sh` by default, or your own) and a topic; an access token for protected topics. On the public server anyone who knows the topic can read it, so pick a hard-to-guess name. |
| Gotify | Your Gotify server's address and the token of an app made there (Apps → Create application). |
| Pushover | Your user key (pushover.net dashboard) and the token of an application you create there. |
| Slack | An incoming webhook of your workspace (Apps → Incoming Webhooks). |
| Email | One or more addresses, separated by commas, in the `Message language` above. It uses the server's SMTP - the `SMTP_*` variables of [Install.md](./Install.md), like account emails - and sends an HTML email: the event as heading, a row per item with the game's cover, and a button to the library (when the public address is set in User registration). |
| Webhook | Any URL; it receives a `POST` with `{"shop", "event", "title", "items": [...]}` as JSON. |

Users get the news by email on their own, with no channel needed: with notifications on and SMTP set up, My account offers "Email me the server's news" to a user with a verified email, in the language chosen in My account. Of the events turned on above, a user gets games added, new updates and DLC, and their own save backups; corrupt files and failed tasks go only to admins and collaborators, who also get everyone's backups.

Account emails (verify your email, reset your password, the SMTP test) go out as HTML too: the shop's name in a header, a heading, a short explanation and the link as a button - spelled out underneath for mail clients that block it - with the plain text beside it.

## Workers

| Setting | Default | Description |
| --- | --- | --- |
| `Worker count` | `2` | Number of worker processes. |
| `Max concurrent I/O tasks` | `1` | How many disk-heavy tasks run at once. |

Workers are the processes that run everything in the background. More of them means more tasks in parallel like identifying, scanning, compressing.

Compressing, decompressing and verifying read and write many GB, and on a hard drive several at once take longer than one after another. The second setting caps them apart, while light tasks keep flowing. Pick it by where your library is:

* __Network share or a single hard drive: `1`__ - avoids seek thrashing, the safe default.
* __SATA SSD: `2` to `3`__ - no seek penalty, so you are limited by CPU.
* __NVMe with spare CPU cores: raise it towards your core count__ - each compression uses about 3 to 4 threads, so the CPU, not the disk, is the ceiling.

## Appearance

| Setting | Default | Description |
| --- | --- | --- |
| `Default style` | `Joy-Con` | The color style of the web UI for everyone: `Joy-Con`, `Ownfoil-Plus` or `Neon` (`appearance.default_style`: `joycon`, `ownfoil`, `neon`). Each person can still pick another one for their own browser from the theme menu. |

## Backup

`Export settings` saves your settings to a file, and `Import settings` loads one. Tick `Without sensitive data` to share the file: it leaves out the Tinfoil keys and the clients' saved values, and importing it keeps the ones you have. For the database and the console keys too, use [Maintenance & backups](#maintenance--backups).

## Clean Library

Makes Ownfoil-Plus forget every file it tracks, with its verification. It can't be undone, so it asks you to type `RESET`. No file on your disk is deleted, and users and settings stay. Scan the library afterwards to find everything again.
