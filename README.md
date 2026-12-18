# <img src="https://github.com/user-attachments/assets/3cfdf010-50c3-41ae-aa86-e31b22466686" height="28"> Ownfoil-Plus
[![Static Badge](https://img.shields.io/badge/github-repo-24292e?logo=github)](https://github.com/EstebanKZL/ownfoil-plus)
[![Latest Release](https://img.shields.io/docker/v/estebankzl/ownfoil-plus?sort=semver&color=0969da)](https://github.com/EstebanKZL/ownfoil-plus/releases/latest)
[![Docker Image Size (latest semver)](https://img.shields.io/docker/image-size/estebankzl/ownfoil-plus?sort=date&arch=amd64&color=fb8500)](https://hub.docker.com/r/estebankzl/ownfoil-plus/tags)  
[![Docker Pulls](https://img.shields.io/docker/pulls/estebankzl/ownfoil-plus?color=06b6d4)](https://hub.docker.com/r/estebankzl/ownfoil-plus)
![Image archs](https://img.shields.io/badge/platforms-amd64%20%7C%20%20arm64%2Fv8%20%7C%20arm%2Fv7%20%7C%20arm%2Fv6-8A2BE2)  
[![Tinfoil Version](https://img.shields.io/badge/Tinfoil-v20.0-da1c5c)](https://tinfoil.io/Download)
[![Sphaira Version](https://img.shields.io/badge/Sphaira-v1.0.6-%233cd57a)](https://github.com/NaGaa95/sphaira)
[![CyberFoil Version](https://img.shields.io/badge/CyberFoil-v1.4.5-firebrick)](https://github.com/luketanti/CyberFoil)
![Web UI languages](https://img.shields.io/badge/Web%20UI-11%20languages-ffc107)

Ownfoil-Plus turns a folder of game files into an organized, verified, self-hosted Nintendo
Switch shop. It works out what you have, shows what is missing or broken, keeps your files
tidy and serves everything to your console - all from one web page, on your own computer,
NAS or server.

<table>
  <tr>
    <td><img src="docs/images/library.jpg" width="400" alt="Library"><br><b>Library</b></td>
    <td><img src="docs/images/game.jpg" width="400" alt="Game page"><br><b>Game page</b></td>
  </tr>
  <tr>
    <td><img src="docs/images/dashboard.jpg" width="400" alt="Dashboard"><br><b>Dashboard</b></td>
    <td><img src="docs/images/stats.jpg" width="400" alt="Stats"><br><b>Stats</b></td>
  </tr>
  <tr>
    <td><img src="docs/images/files.jpg" width="400" alt="Files"><br><b>Files</b></td>
    <td><img src="docs/images/sagas.jpg" width="400" alt="Sagas"><br><b>Sagas</b></td>
  </tr>
  <tr>
    <td><img src="docs/images/settings.jpg" width="400" alt="Settings"><br><b>Settings</b></td>
    <td><img src="docs/images/game-light.jpg" width="400" alt="Light theme"><br><b>Light theme</b></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/images/mobile.jpg" width="220" alt="On a phone"><br><b>On a phone</b></td>
  </tr>
</table>

## Install

| You have | Use |
| --- | --- |
| Docker (NAS, Raspberry Pi, server) | `docker run -d -p 8465:8465 -v /your/games:/games -v ./config:/app/config -v ./data:/app/data --name ownfoil-plus estebankzl/ownfoil-plus` |
| Windows, macOS or Linux, without Docker | [The program for your system](./Install.md#using-the-desktop-program): unpack and open |
| Kubernetes | [The Helm chart](./Install.md#using-the-helm-chart) |

Then open `http://localhost:8465`. Every option, updates, HTTPS and account emails:
[Install.md](./Install.md). The image is rebuilt weekly, not just on each release, so it
keeps picking up security patches.

> [!CAUTION]
> There is __no website associated with this project__, only this GitHub repo.  
> Ownfoil-Plus is published __only on this repository's [releases page](https://github.com/EstebanKZL/ownfoil-plus/releases) and its [Docker Hub image](https://hub.docker.com/r/estebankzl/ownfoil-plus)__ - DO NOT download or run anything related to Ownfoil-Plus from anywhere else.

## Use it

1. **Create the admin account** - until then, anyone who reaches the page can change your shop.
2. **Upload your console keys** in `Settings > Titles`, so files are recognized whatever their name.
3. **Add your games folder** in `Settings > Library > Paths`. It is scanned right away.
4. **Set up your console** with the values the `Setup` page shows.

| Page | What it is for |
| --- | --- |
| Library | Your games as cards, a grid or a list: pending updates, missing DLC, favourites and filters |
| Game page | Versions, DLC, the firmware it needs, its files to download, and its details and cover, which you can correct |
| Upcoming and Sagas | Games to come, with a wishlist per user, and which games of each series you miss |
| Files admin page | Search any file; verify, compress, combine, split or delete it; clean up duplicates and old updates |
| Tasks, Stats, Dashboard | What is running now, where the space goes, who downloaded what, and what needs attention |
| Saves | Each user's save backups, uploaded by JKSV from the console |
| Services, Settings | Turn each part on or off, and configure it |

It also has users with separate permissions, optional public registration (email or Google),
LAN discovery so the console finds the shop by itself, notifications (Discord, Telegram,
email and more), daily backups, light and dark themes, and 11 languages: English, Español,
Français, Deutsch, Italiano, Português, Nederlands, Русский, 日本語, 한국어 and 简体中文.

Every page and setting is explained in [Usage.md](./Usage.md).

## What is in each folder

```
app/                  the server: pages, API, tasks, shop protocols
  clients/            Tinfoil, Sphaira and CyberFoil
  containers/         reading, verifying and compressing game files
  gql/                the GraphQL API the pages use
  locales/            translations (English and Spanish are in i18n.py)
  migrations/         database changes between versions
  static/, templates/ the web interface (libraries from others in static/vendor/)
  titledb/            the game catalogue: download and lookup
chart/                Helm chart for Kubernetes
docker/               what the container runs when it starts
docs/                 screenshots and the changes of the first versions
ownfoil/              the command that runs the server without Docker
packaging/            how the Windows, macOS and Linux programs are built
tests/                automated tests
.github/              tests, security checks and publishing, run by GitHub
```

At the root: `Dockerfile` and `docker-compose.yml`, `requirements.txt` and `pyproject.toml`
(dependencies and version), the guides (`README.md`, `Install.md`, `Usage.md`, and
`DOCKERHUB.md` for the Docker Hub page), `CHANGELOG.md`, `NOTICE.md` and `LICENSE.md`.

## For developers

You need Python 3.13 or 3.14, the versions it is tested with.

```
python -m venv .venv
.venv\Scripts\activate            # on Linux and macOS: source .venv/bin/activate
pip install -r requirements.txt pytest pytest-xdist
python -m ownfoil.cli ../ownfoil-data --no-browser
python -m pytest -q -n auto
```

The fourth line opens the server on port `8465`, with its settings and data in `ownfoil-data/`, outside the
repository so they can't be uploaded by mistake;
the last one runs every test. On Windows, set `PYTHONUTF8=1` before the tests.

**The programs** are not built by hand: GitHub builds the six of them (Windows, macOS and
Linux) and attaches them to each [release](https://github.com/EstebanKZL/ownfoil-plus/releases)
with a `.sha256` file. To try one on your system: `pip install pyinstaller`, then
`pyinstaller packaging/ownfoil.spec --noconfirm`; it is left in `dist/`.

**Publishing a version:**

1. On a new branch, raise the version in `pyproject.toml` and write what changed in `CHANGELOG.md`.
2. Open a pull request to `main`, wait for the checks to pass and merge it.
3. Create the release as a **draft**, with the version as its tag.
4. Run the `Desktop builds` workflow with that tag and wait for the six programs.
5. Publish the draft. GitHub then tests, builds and uploads the Docker image.

## Security and privacy

- **Never uploaded or shared**: your console keys, `config/` (passwords, settings, database)
  and `data/` (catalogue, artwork, saves). Git ignores them, along with `.env` files,
  caches, virtual environments and builds.
- Back up `config/`, and from `data/` what your users added: `saves/`, `avatars/` and
  `media/` (save backups, profile pictures and your own covers). The rest downloads again.
- To open your shop to the internet, put it behind HTTPS first: [how](./Install.md#remote-access-and-https).

## About this fork

Ownfoil-Plus is a fork of [Ownfoil](https://github.com/a1ex4/ownfoil), created by
[@a1ex4](https://github.com/a1ex4), distributed under the same **GNU AGPLv3** license. What
changed in each version is in [CHANGELOG.md](./CHANGELOG.md).

The web UI's design is inspired by
[Switch Library Manager Web](https://github.com/DeLFuS77/switch-library-manager-web), and
compression takes [NXPress](https://github.com/DeLFuS77/NXPress) as its reference, both by
[@DeLFuS77](https://github.com/DeLFuS77). NUP files follow the
[NUP](https://github.com/a55uka/nup) format by [@a55uka](https://github.com/a55uka). Full
details in [NOTICE.md](NOTICE.md).

Thanks also to [@blawar](https://github.com/blawar) for Tinfoil, Fs, the nsz format and
TitleDB, [@nicoboss](https://github.com/nicoboss) for
[nsz](https://github.com/nicoboss/nsz), and [@seiya-dev](https://github.com/seiya-dev) for
[NSTools](https://github.com/seiya-dev/NSTools).
