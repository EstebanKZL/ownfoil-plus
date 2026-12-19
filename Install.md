# Installing Ownfoil-Plus

Ownfoil-Plus is a web server on port `8465`. It runs on a NAS, a Raspberry Pi, an old
laptop or your own computer.

1. Install it: [with Docker](#using-docker), [with the program for Windows, macOS or Linux](#using-the-desktop-program), or [with Helm](#using-the-helm-chart)
2. [Open it for the first time](#first-run)

Later, if you need it: [updating](#updating) ·
[environment variables](#environment-variables) ·
[email and Google sign-in](#public-registration-email-smtp-and-google-sign-in) ·
[opening it to the internet](#remote-access-and-https) ·
[finding the shop by itself on your network](#lan-discovery) ·
[Prometheus](#monitoring-with-prometheus)

> [!CAUTION]
> There is __no website associated with this project__, only this GitHub repo.  
> Ownfoil-Plus's programs are published __only on this repository's [releases page](https://github.com/EstebanKZL/ownfoil-plus/releases)__, with a checksum next to each - DO NOT download or execute anything related to Ownfoil-Plus from anywhere else.

# Using Docker

New to Docker? Start with [its installation guide](https://docs.docker.com/engine/install/).

**With one command**, changing `/your/game/directory` for your folder:

```
docker run -d -p 8465:8465 \
   -v /your/game/directory:/games \
   -v ./config:/app/config \
   -v ./data:/app/data \
   --name ownfoil-plus \
   estebankzl/ownfoil-plus
```

**With Docker Compose**, which keeps the configuration in a file: save this as
`docker-compose.yml` and run `docker compose up -d` in the same folder.

```yaml
services:
  ownfoil-plus:
    container_name: ownfoil-plus
    image: estebankzl/ownfoil-plus:latest
    # environment:
    #   - PUID=1000                  # owner of the files it writes
    #   - PGID=1000
    #   - USER_ADMIN_NAME=admin      # creates or updates an admin at every start
    #   - USER_ADMIN_PASSWORD=change-me
    volumes:
      - /your/game/directory:/games
      - ./config:/app/config
      - ./data:/app/data
    ports:
      - "8465:8465"
    restart: unless-stopped
```

The repository's [docker-compose.yml](./docker-compose.yml) has every option, commented.
To see what the container says: `docker logs -f ownfoil-plus`.

## Volumes

| Container path | What to mount there |
| --- | --- |
| `/games` | Your library. Mount as many folders as you like and add each one in `Settings`. |
| `/app/config` | Settings, database, console keys and backups. __Back this one up.__ |
| `/app/data` | The game catalogue and artwork, which download again by themselves. Also what your users add, which doesn't: save backups (`saves/`), profile pictures (`avatars/`) and the covers you chose (`media/`). Back those up too. |

## Available versions

| Image tag | What you get |
| --- | --- |
| `latest` | The newest release, rebuilt every week with fresh security patches. |
| `6.2.5.67` | That exact release. Every version is on the [releases page](https://github.com/EstebanKZL/ownfoil-plus/releases). |

# Using the desktop program

For a computer that holds your games and shares them on your network, without Docker or
Python. Download the file for your system from the
[releases page](https://github.com/EstebanKZL/ownfoil-plus/releases):

| System | File |
|---|---|
| Windows (most PCs) | `Ownfoil-Plus-<version>-windows-x64.zip` |
| Windows on ARM | `Ownfoil-Plus-<version>-windows-arm64.zip` |
| macOS with Apple chip (M1 or newer) | `Ownfoil-Plus-<version>-macos-apple.tar.gz` |
| macOS with Intel chip | `Ownfoil-Plus-<version>-macos-intel.tar.gz` |
| Linux, PC | `Ownfoil-Plus-<version>-linux-x64.tar.gz` |
| Linux on ARM 64-bit (Raspberry Pi 4/5 with a 64-bit system) | `Ownfoil-Plus-<version>-linux-arm64.tar.gz` |

A Raspberry Pi with a 32-bit system uses the Docker image.

Unpack it where you want it to live and run `Ownfoil-Plus` (`Ownfoil-Plus.exe` on Windows).
The web UI opens in your browser. Keep the window open while you use it: closing it stops
the server.

- **Windows and macOS warn** the first time, because the programs aren't signed with a paid certificate. On Windows choose *More info > Run anyway*; on macOS right-click the program, *Open*, and confirm. To be sure it is the one published here, compare it with its `.sha256`.
- **Your settings and data** are in `config/` and `data/`, next to the program. To update, unpack the new version over the same folder: they stay.
- **Options**: another folder for the data as the first argument (`Ownfoil-Plus D:\ownfoil-data`), and `--no-browser` to not open the browser. The [environment variables](#environment-variables) work too.

# Using the Helm chart

There is no chart repository to add: clone this repo and, from its [`chart/`](./chart) folder, edit `values.yaml` and run:

```
helm upgrade --install ownfoil-plus ./ -n namespace -f values.yaml
```

# First run

Open `http://localhost:8465` on the same computer, or `http://192.168.1.100:8465` (with the server's address) from another device. The first start creates `config` and `data` and downloads the game catalogue.

> [!CAUTION]
> Until an admin account is created, __authentication is disabled and anyone who can reach the Web UI can change the configuration of your shop__. Creating that account is the first thing to do.

Continue with the [first steps](./Usage.md#first-steps).

# Updating

* Docker Compose: `docker compose pull && docker compose up -d`
* Docker: `docker pull estebankzl/ownfoil-plus`, then remove the container and create it again with the same command
* Desktop program: unpack the new version over the same folder
* Helm: change `image.tag` and run the `helm upgrade` command again

# Environment variables

All optional.

| Variable | Description |
| --- | --- |
| `PUID` / `PGID` | Docker: user and group that own the files it writes, `1000:1000` by default. Use the ones the `id` command gives for your user. |
| `USER_ADMIN_NAME` / `USER_ADMIN_PASSWORD` | Creates (or updates) an admin user at every startup. |
| `USER_GUEST_NAME` / `USER_GUEST_PASSWORD` | Creates (or updates) a regular user with shop access at every startup. |
| `OWNFOIL_SECRET_KEY` (or `SECRET_KEY`) | Signs login cookies and the links in account emails. When unset, a random one is kept in `config/.secret_key` - keep that file private. `OWNFOIL_SECRET_KEY` wins when both are set. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | The mail server: see [Email](#2-email-smtp). |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Sign in with Google: see [its steps](#3-sign-in-with-google). |
| `OWNFOIL_METRICS_TOKEN` | Lets [Prometheus](#monitoring-with-prometheus) read `/metrics` without an admin password. |

# Public registration: email (SMTP) and Google sign-in

People can make their own accounts with a form (needs email) or with Google. Password
resets need email too. The secrets go only in environment variables, never in
`settings.yaml` or the web UI.

## 1. The server's public address

Set `Settings > User registration > Server's public address` to the address people use, such as
`https://shop.example.com`. The links in emails and Google's answer go there. It must be
the real one, behind your [reverse proxy](#remote-access-and-https): it is never taken from
the request, which anyone can forge.

## 2. Email (SMTP)

| Variable | Example | Notes |
| --- | --- | --- |
| `SMTP_HOST` | `smtp.gmail.com` | Required. |
| `SMTP_FROM` | `Ownfoil-Plus <shop@example.com>` | Required. The sender; many providers only accept your own address. |
| `SMTP_SECURITY` | `TLS` | `TLS` (STARTTLS), `SSL` or `NONE`. Default `TLS`. |
| `SMTP_PORT` | `587` | Default 587 for `TLS`, 465 for `SSL`. |
| `SMTP_USER` | `shop@example.com` | Leave empty for a relay that needs no login. |
| `SMTP_PASSWORD` | an app password | |

| Provider | `SMTP_HOST` | `SMTP_SECURITY` / `SMTP_PORT` | Password |
| --- | --- | --- | --- |
| Gmail / Google Workspace | `smtp.gmail.com` | `TLS` / `587` | An [app password](https://myaccount.google.com/apppasswords) (needs 2-step verification), not your Google password. |
| Outlook.com / Microsoft 365 | `smtp.office365.com` | `TLS` / `587` | Your account password, or an app password with 2-step verification. |
| Brevo, Mailgun, SendGrid, Amazon SES... | the provider's SMTP host | `TLS` / `587` | The SMTP key the provider gives you. |
| Your own mail server or relay | its host name | as it is set up | - |

In Docker Compose:

```yaml
    environment:
      - SMTP_HOST=smtp.gmail.com
      - SMTP_PORT=587
      - SMTP_SECURITY=TLS
      - SMTP_USER=shop@example.com
      - SMTP_PASSWORD=abcd efgh ijkl mnop      # a Gmail app password
      - SMTP_FROM=Ownfoil-Plus <shop@example.com>
```

With `docker run`, pass each one with `-e`, as in `-e SMTP_HOST=smtp.gmail.com`. Create the
container again after changing them (`docker compose up -d`).

**Check it**: `Settings > User registration` shows `Email (SMTP): Set up`, and `Send a test email
to` sends one to the address you type. If it fails, the message says why.

## 3. Sign in with Google

1. Open the [Google Cloud console](https://console.cloud.google.com/), create a project
   (or pick one) and go to `APIs & Services`.
2. In `OAuth consent screen`, choose `External` and fill in the app name and your email.
   The scopes are the basic ones: `openid`, `email` and `profile`. In `Testing`, only the
   test users you add can sign in; `Publish app` opens it to everyone (these scopes need no
   Google review).
3. In `Credentials > Create credentials > OAuth client ID`, choose `Web application`. As
   **authorized redirect URI**, put your public address followed by
   `/login/google/callback`. Copy the **Client ID** and **Client secret** it gives you.
4. Give them to the container:

```yaml
    environment:
      - GOOGLE_CLIENT_ID=1234567890-abc123.apps.googleusercontent.com
      - GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxxxxx
      - GOOGLE_REDIRECT_URI=https://shop.example.com/login/google/callback
```

`GOOGLE_REDIRECT_URI` must be exactly the one in the Google console (`https`, no slash at
the end). Google only accepts `https`, except for `http://localhost`: a server you reach at
`http://192.168.1.100:8465` needs a domain with HTTPS for this.

**Check it**: `Settings > User registration` shows `Google sign-in: Set up`, and the sign-in page
shows `Sign in with Google`.

## 4. Turn it on

`Settings > User registration > Allow public registration`, or its switch in `Services`. New
accounts get shop access only, never the administration or the saves. How each way of
signing up works: [User registration](./Usage.md#user-registration).

# Remote access and HTTPS

To reach your shop from the internet, put a reverse proxy (nginx, Caddy, Traefik...) with
HTTPS in front of it. It must:

* **Send the `X-Forwarded-Proto` header and not serve the shop over plain `http`** (or redirect it to `https`). The [host verification](./Usage.md#shop) only works on secure requests: with `http` open, anyone who learns your address can use your shop.
* **Allow large requests**. In nginx, `client_max_body_size 64m;` keeps web uploads fast: they go in pieces of up to 64 MiB, and shrink down to 512 KiB if the proxy refuses them (its default is `1m`). On your own network, uploading through the server's local address is usually much faster.
* **For the [save vault](./Usage.md#save-vault)**, let the WebDAV methods (`PROPFIND`, `MKCOL`, `MOVE`, `PUT`, `DELETE`) and bodies of several GB (`client_max_body_size 4g;`) through to `/dav/`. Better still, keep that path on your network or behind a VPN.

Then set `Shop URL` in `Settings` to the same address: see [Shop](./Usage.md#shop).

# LAN discovery

Lets Sphaira and other compatible clients find the shop on your network, with no address to type. Turn it on in `Services` (or `Settings > Server network`). It uses UDP port `8465`:

* **Docker**: the container must use the host's network. Add `network_mode: host` to `docker-compose.yml` instead of `ports`, or `--network host` to `docker run`.
* **Windows**: the firewall must allow the app on private networks.

# Monitoring with Prometheus

`/metrics` gives files and total size, unidentified files, games owned, complete and up to date, files per verification status, tasks per status, downloads, disk space and reachability per library, number and age of the backups, users, and whether the shop is public. `/api/health` is a separate check that the server is alive, with no sign-in.

It needs an admin account or, better, the token in `OWNFOIL_METRICS_TOKEN`:

```yaml
scrape_configs:
  - job_name: ownfoil-plus
    static_configs:
      - targets: ['ownfoil-plus:8465']
    # either an admin account...
    basic_auth:
      username: admin
      password: your-admin-password
    # ...or, with OWNFOIL_METRICS_TOKEN set on the container:
    # authorization:
    #   credentials: your-metrics-token
```

Useful alerts: `ownfoil_library_online == 0`, `ownfoil_tasks{status="failed"} > 0`, `time() - ownfoil_backup_last_timestamp_seconds > 2 * 86400`, and free space from `ownfoil_library_disk_free_bytes / ownfoil_library_disk_total_bytes`.
