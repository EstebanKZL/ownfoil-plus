# Ownfoil-Plus

[![GitHub repo](https://img.shields.io/badge/github-repo-24292e?logo=github)](https://github.com/EstebanKZL/ownfoil-plus)
[![Latest Release](https://img.shields.io/docker/v/estebankzl/ownfoil-plus?sort=semver&color=0969da)](https://github.com/EstebanKZL/ownfoil-plus/releases/latest)
[![Docker Image Size](https://img.shields.io/docker/image-size/estebankzl/ownfoil-plus?sort=date&arch=amd64&color=fb8500)](https://hub.docker.com/r/estebankzl/ownfoil-plus/tags)
[![Docker Pulls](https://img.shields.io/docker/pulls/estebankzl/ownfoil-plus?color=06b6d4)](https://hub.docker.com/r/estebankzl/ownfoil-plus)
![Platforms](https://img.shields.io/badge/platforms-amd64%20%7C%20arm64%2Fv8%20%7C%20arm%2Fv7%20%7C%20arm%2Fv6-8A2BE2)
![Web UI languages](https://img.shields.io/badge/Web%20UI-11%20languages-ffc107)

Ownfoil-Plus turns a folder of game files into an organized, verified, self-hosted Nintendo Switch library and shop. It works out what you have, shows what is missing or broken, keeps your files tidy and serves everything to your console and your browser, from one web page in 11 languages.

| | |
|---|---|
| ![Library: every game with its cover, firmware, updates and DLC](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/library.jpg) | ![A game's page: versions, firmware, saga and files](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/game.jpg) |
| **Library** - covers, firmware, pending updates and missing DLC at a glance | **Game page** - your version against the latest, the firmware it needs, its saga |
| ![Dashboard: what needs attention and what happened lately](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/dashboard.jpg) | ![Stats: space by format and library, verification, content by type](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/stats.jpg) |
| **Dashboard** - what needs attention, storage, latest additions and downloads | **Stats** - space by format and library, verification, content by type |
| ![Files: verification, duplicates, compression and combining](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/files.jpg) | ![Sagas: the series you own games of and what's missing](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/sagas.jpg) |
| **Files** - verification, duplicates, outdated updates, compress and combine | **Sagas** - the series you have games of, and what you're missing |
| ![Settings: every option grouped by topic](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/settings.jpg) | ![Light theme](https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/game-light.jpg) |
| **Settings** - grouped by topic, each option under the switch it depends on | **Light and dark themes**, three styles, 11 languages |

<p align="center"><img src="https://raw.githubusercontent.com/EstebanKZL/ownfoil-plus/main/docs/images/mobile.jpg" alt="The Library on a phone" width="280"></p>

## Quick start

```bash
docker run -d -p 8465:8465 \
   -v /path/to/your/library:/games \
   -v ./config:/app/config \
   -v ./data:/app/data \
   -e USER_ADMIN_NAME=admin -e USER_ADMIN_PASSWORD=change-me \
   --name ownfoil-plus \
   estebankzl/ownfoil-plus
```

Or with Docker Compose:

```yaml
services:
  ownfoil-plus:
    container_name: ownfoil-plus
    image: estebankzl/ownfoil-plus:latest
    environment:
      - PUID=1000                 # owner of the files it writes
      - PGID=1000
      - USER_ADMIN_NAME=admin     # created/updated at every start
      - USER_ADMIN_PASSWORD=change-me
    volumes:
      - /path/to/your/library:/games
      - ./config:/app/config
      - ./data:/app/data
    ports:
      - "8465:8465"
    # LAN discovery needs host networking (remove "ports" above if you use it):
    # network_mode: host
    restart: unless-stopped
```

Then open `http://<your-server-ip>:8465`, sign in, upload your console keys and add `/games` in **Settings**.

> **Create the admin account first.** Until one exists, anyone who can reach the web UI can change the configuration.

## Volumes and ports

| Path / port | What it is |
| --- | --- |
| `/games` | Your library. Mount as many folders as you like and add each one in Settings. |
| `/app/config` | Settings, database, keys and backups. **Back this one up.** |
| `/app/data` | Game catalogue and artwork, which download again. Back up `saves/`, `avatars/` and `media/` (save backups, profile pictures, your own covers). |
| `8465/tcp` | Web UI, shop, and WebDAV for JKSV (`/dav/`). |
| `8465/udp` | LAN discovery (needs `network_mode: host`). |

## Environment variables

| Variable | What it does |
| --- | --- |
| `PUID` / `PGID` | User and group that own the files it writes. Default `1000:1000`. |
| `USER_ADMIN_NAME` / `USER_ADMIN_PASSWORD` | Creates (or updates) an admin at every start. |
| `USER_GUEST_NAME` / `USER_GUEST_PASSWORD` | Creates (or updates) a regular user with shop access at every start. |
| `OWNFOIL_SECRET_KEY` | Signs login cookies and email links. Generated and kept in `config/.secret_key` when unset. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Mail server for account emails. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Sign in with Google. |
| `OWNFOIL_METRICS_TOKEN` | Token for Prometheus to read `/metrics` without an admin password. |

Email and Google, step by step with Gmail and Outlook: [Public registration](https://github.com/EstebanKZL/ownfoil-plus/blob/main/Install.md#public-registration-email-smtp-and-google-sign-in).

## Tags

- `latest` - the newest release, rebuilt every week.
- `6.2.5.N` - a specific release (see [releases](https://github.com/EstebanKZL/ownfoil-plus/releases)).

## What it does

- **Knows your library**: identifies NSP, NSZ, XCI, XCZ and NUP files by what they hold, and shows the updates and DLC you miss and the firmware each game needs.
- **Looks after it**: verifies every file, organizes folders and names with your templates, compresses to NSZ/XCZ, combines and splits, and cleans up duplicates and old updates.
- **Serves your consoles**: a private or public shop for **Tinfoil**, **Sphaira** and **CyberFoil**, with LAN discovery so Sphaira finds it by itself.
- **Is nice to browse**: a page per game with its files to download, upcoming releases with a wishlist, sagas, favourites, search with Ctrl+K, and covers and details you can correct.
- **Shares it safely**: users with separate permissions, optional public registration by email or Google, and a save vault where JKSV uploads each user's saves.
- **Keeps you in control**: a dashboard, a Files admin page, live tasks, statistics and download history, resumable web uploads, daily backups, and notifications by Discord, Telegram, ntfy, Gotify, Pushover, Slack, email or webhook.
- **Works on your phone**, with a real mobile layout, and installs as an app.

## Why this image

- **Rebuilt on a schedule, not just on release**: `latest` is rebuilt every week from the newest release, with fresh security patches even when the code didn't change.
- **Checked before it ships**: a full test suite, `pip-audit` on the dependencies and a Trivy scan that fails on fixable critical or high vulnerabilities. pip itself is removed from the image.
- **Multi-arch**: `amd64`, `arm64/v8`, `arm/v7` and `arm/v6` - the same image on a NAS, a Raspberry Pi or a server.
- **Works offline on your LAN**: every script, style and font comes from the container. No CDN, no tracking.
- **Easy to monitor**: `/api/health` for Docker and uptime monitors, `/metrics` for Prometheus.

## Documentation

- Installing, HTTPS, email and Prometheus: [Install.md](https://github.com/EstebanKZL/ownfoil-plus/blob/main/Install.md)
- Every page and setting: [Usage.md](https://github.com/EstebanKZL/ownfoil-plus/blob/main/Usage.md)
- What changed in each version: [CHANGELOG.md](https://github.com/EstebanKZL/ownfoil-plus/blob/main/CHANGELOG.md)
- Source code, issues and releases: https://github.com/EstebanKZL/ownfoil-plus

## About this project

Ownfoil-Plus is a modified version of Ownfoil, an open-source project created by [@a1ex4](https://github.com/a1ex4), distributed under the GNU AGPLv3 license. As required by the AGPLv3, the complete source code of this modified version - including these changes - is publicly available at https://github.com/EstebanKZL/ownfoil-plus.
