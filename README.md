# GLORYX

GLORYX is a Python gaming automation application with a web control panel. It contains the original bot workers, account tools, guest generation, team/clan and BR systems, game communication modules, and generated protobuf modules. This guide is for installing and operating it on a Linux VPS without replacing its existing launcher or protocol code.

> **Security first:** The first-install admin password defaults to `sujon` when `ADMIN_PASSWORD` is not set. Set a unique password in `.env` before starting on a networked VPS. The application currently has legacy API authorization and TLS-verification concerns (see [Security](#security-recommendations)); do not expose port 20000 directly to the public internet.

## Features

- Existing Python bot runtime and worker management.
- Account storage and account controls, guest generation, team/squad and clan functionality, BR/rank automation, and game communication.
- Existing aiohttp routes for login/registration, stats/state/progress, accounts, teams, clan information, logs, user operations, coupons/notices, and administrator operations.
- GLORYX-branded login and overview interface.
- Shell helpers for install, autoload start, stop, restart, status, logs, backup, and guarded Git updates.

The dashboard presents existing APIs; not every backend operation has a dedicated dashboard button. External game-service operations need valid upstream services and accounts.

## System requirements

- **OS:** Ubuntu or Debian recommended; other Linux distributions can work if Python and native build prerequisites are available.
- **Python:** Python 3.10 or newer. Python 3.11/3.12 are recommended. Protobuf modules were generated with a recent protobuf compiler; install dependencies from the included requirements file.
- **VPS sizing:** One or two bots: 2 vCPU / 2 GB RAM is a practical starting point. For multiple squads or account generation, start at 4 vCPU / 4 GB RAM and monitor actual usage. These are operational estimates, not tested minimums.
- **Disk/network:** 2 GB free disk is recommended for the environment, logs, and private backups. Outbound internet access is required for game/API services; inbound access is only needed for dashboard access or a reverse proxy.
- **Packages:** `python3`, `python3-venv`, `python3-pip`, `git`, `build-essential`, `python3-dev`, `libffi-dev`, `libssl-dev`, and optionally `curl`, `tmux`, or `screen`.

## Fresh Ubuntu/Debian installation

Run each block on a new VPS. If your provider uses a non-root account, use `sudo` where shown.

### 1. Update and install operating system packages

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y git ca-certificates python3 python3-venv python3-pip python3-dev build-essential libffi-dev libssl-dev curl
```

Confirm Python is at least 3.10:

```bash
python3 --version
```

If the version is older than 3.10, install a supported Python release using your distribution's trusted package repository or provider image. Do not replace the system Python executable.

### 2. Clone the repository

```bash
cd "$HOME"
git clone https://github.com/sujonahmeddev/GLORYX.git
cd "$HOME/GLORYX"
```

If the repository is private, first configure GitHub access on the VPS using a secure method; never paste credentials into shell commands or commit them.

### 3. Create environment and install dependencies

Recommended one-command setup:

```bash
chmod +x install.sh gloryx.sh
./install.sh
```

Or do it manually:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
mkdir -p teams assets templates logs backups
```

`install.sh` checks Python, creates `.venv` only if absent, installs the listed runtime dependencies, and creates `.env` from `.env.example` only if it does not already exist. It does not overwrite runtime account files.

### 4. Configure the application and admin password

```bash
cd "$HOME/GLORYX"
cp -n .env.example .env
nano .env
chmod 600 .env
```

Change `ADMIN_PASSWORD` to a long, unique value before the first launch. `.env` is shell-style `KEY=value` and is read by `gloryx.sh`; quote special characters as valid shell values. Supported variables:

| Variable | Default | Purpose |
|---|---:|---|
| `ADMIN_PASSWORD` | `sujon` | Password used to provision the initial `admin` user if no `users.json` admin exists; also checked by the separate admin login endpoint. |
| `WEB_HOST` | `0.0.0.0` | aiohttp listening interface. Use `127.0.0.1` only when a local reverse proxy will connect to it. |
| `WEB_PORT` | `20000` | aiohttp listening port. Must be an available TCP port. |
| `AUTO_JOIN_CLAN_ID` | empty | Existing optional automatic clan-join setting. |

The application itself does not load `.env`; the provided `gloryx.sh` wrapper exports it before starting. If you start Python directly, export variables in that shell first (shown below). Never place real credentials in source files.

### Admin login and password changes

On a fresh data directory, the first `admin` user record is created when the user login endpoint initializes `users.json`; its user password is hashed. Log in at `/login` with username `admin` and the value of `ADMIN_PASSWORD` (fresh-install fallback: `sujon`). Change the password before any public exposure.

The existing `/api/user/change_password` endpoint changes the logged-in user's **user account** password. The dashboard does not currently provide a password-change form. You can call it from the browser console while logged in (same-origin session cookie is sent automatically):

```javascript
fetch('/api/user/change_password', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({old_password: 'CURRENT_PASSWORD', new_password: 'NEW_LONG_PASSWORD'})
}).then(r => r.json()).then(console.log)
```

The legacy admin login endpoint `/api/admin/login` separately checks the `ADMIN_PASSWORD` environment variable. Changing the admin user's password does not change that separate endpoint's password; update `.env` and restart if you rotate that credential. The existing admin API session handling and endpoint access controls need review before public use.

If the admin user password is lost, stop GLORYX and run the interactive reset helper. It creates a private backup first, prompts without echoing the password, hashes the replacement, and preserves other records in `users.json`:

```bash
cd "$HOME/GLORYX"
./gloryx.sh stop
./gloryx.sh reset-admin
```

This resets only the `admin` user password. If you also use `/api/admin/login`, separately change `ADMIN_PASSWORD` in `.env` and keep that file mode `600`. Never delete `users.json` to reset access.

### 5. First start and normal operation

For the original interactive first-time account workflow, run in a terminal:

```bash
cd "$HOME/GLORYX"
set -a
. ./.env
set +a
.venv/bin/python main.py
```

The web listener starts when `main()` begins, then the original interactive flow can ask for account setup. Do not use that interactive command under `nohup` or a non-interactive service. To launch existing saved accounts, use autoload:

```bash
./gloryx.sh start
```

This runs `main.py --autoload` in the background and records a PID. For a direct foreground autoload session:

```bash
set -a; . ./.env; set +a
.venv/bin/python -u main.py --autoload
```

### 6. Dashboard and login addresses

Routes checked in `main.py`:

- Login: `http://YOUR_VPS_PUBLIC_IP:20000/login` (also `/`)
- Dashboard: `http://YOUR_VPS_PUBLIC_IP:20000/dashboard`
- Admin entry page: `http://YOUR_VPS_PUBLIC_IP:20000/admin-panel`
- Health response: `http://YOUR_VPS_PUBLIC_IP:20000/api/ping`

Find your public IP in your VPS provider's control panel. Do not depend on a guessed IP discovery command. The port defaults to `20000` but can be changed with `WEB_PORT`; use the configured port in URLs and firewall rules.

**Public access warning:** The current legacy API is not fully protected by authentication. Prefer a private VPN or source-IP allowlist. Do not open port 20000 to everyone. A TLS reverse proxy alone encrypts traffic but does not correct missing API authorization.

## Firewall and HTTPS

For UFW, allow SSH first so you do not lock yourself out. If the app is only reachable through a reverse proxy on the same VPS, do not open port 20000 publicly; configure `WEB_HOST=127.0.0.1` in `.env` and proxy locally. If you intentionally allow a trusted client IP directly, substitute its public IP below:

```bash
sudo ufw allow OpenSSH
sudo ufw allow from TRUSTED_CLIENT_PUBLIC_IP to any port 20000 proto tcp
sudo ufw enable
sudo ufw status
```

For public use, set up Nginx or Caddy with HTTPS and restrict access (VPN, authentication at the proxy, and/or IP allowlist). Use a firewall to block direct external connections to port 20000. HTTPS is essential for protecting session cookies in transit.

## Keep it running: management commands

The helper keeps one managed PID and uses the autoload path. Do not start another copy manually while it is running.

```bash
./gloryx.sh start       # start one background autoload instance
./gloryx.sh status      # check managed PID
./gloryx.sh logs        # follow logs; Ctrl+C exits the viewer, not GLORYX
./gloryx.sh stop        # stop managed process
./gloryx.sh restart     # stop then start
```

Logs are written to `logs/gloryx.log`. Check `./gloryx.sh status` and the log tail before starting again. If a VPS reboots, the `nohup` process does not automatically restart; use systemd or tmux/screen as described below.

### Optional tmux or screen

Install one if needed:

```bash
sudo apt install -y tmux
```

Start a persistent interactive session (useful for the first-time wizard):

```bash
tmux new -s gloryx
cd "$HOME/GLORYX"
set -a; . ./.env; set +a
.venv/bin/python -u main.py
```

Detach with `Ctrl+B`, then `D`; return with `tmux attach -t gloryx`. Stop the application with Ctrl+C inside the session. A tmux session survives SSH disconnects, but normally does not auto-start after reboot.

### Optional systemd service

Use this only on a system that has systemd (`command -v systemctl`). The following runs existing accounts with autoload. Set `WEB_HOST=127.0.0.1` in `.env` if a reverse proxy is on the same machine.

```bash
cd "$HOME/GLORYX"
sudo tee /etc/systemd/system/gloryx.service >/dev/null <<EOF
[Unit]
Description=GLORYX bot and control panel
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$HOME/GLORYX
EnvironmentFile=$HOME/GLORYX/.env
ExecStart=$HOME/GLORYX/.venv/bin/python -u $HOME/GLORYX/main.py --autoload
Restart=on-failure
RestartSec=5
UMask=0077
StandardOutput=append:$HOME/GLORYX/logs/gloryx-systemd.log
StandardError=append:$HOME/GLORYX/logs/gloryx-systemd.log

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now gloryx.service
sudo systemctl status gloryx.service
```

Manage and inspect it with:

```bash
sudo systemctl stop gloryx.service
sudo systemctl restart gloryx.service
sudo systemctl status gloryx.service
sudo journalctl -u gloryx.service -n 100 --no-pager
```

Do not also run `./gloryx.sh start` while systemd owns the process. If your systemd does not support `StandardOutput=append:`, remove those two lines and rely on `journalctl`.

## Stop, restart, logs, and status

For a process started by the helper:

```bash
cd "$HOME/GLORYX"
./gloryx.sh status
./gloryx.sh logs
./gloryx.sh stop
./gloryx.sh start
```

For a foreground process, press `Ctrl+C`. For systemd, use `systemctl` instead. Avoid broad commands such as `pkill -f python`, which can stop unrelated Python services.

## Backup and restore

Runtime data is local and sensitive. The project may create `accounts.json`, `token_cache.json`, `devices.json`, `glory.json`, `clan_history.json`, `clan_state.json`, `users.json`, `coupons.json`, `notices.json`, and files under `teams/`. `.env` holds deployment configuration. Files may not exist until the application has run.

Create a private compressed backup:

```bash
cd "$HOME/GLORYX"
./gloryx.sh backup
ls -lh backups/
```

The helper includes present runtime JSON files, `.env`, and `teams/`. Keep backups private (`chmod 600` is applied) and copy them securely off the VPS. Do not upload them to GitHub or attach them to public issues.

Restore only while GLORYX is stopped. Make a backup of the current state first, then extract a known backup from the project directory:

```bash
cd "$HOME/GLORYX"
./gloryx.sh stop
./gloryx.sh backup
 tar -xzf backups/gloryx-YYYYMMDDTHHMMSSZ.tar.gz -C "$HOME/GLORYX"
chmod 600 .env 2>/dev/null || true
./gloryx.sh start
```

Replace the timestamped archive name with the real filename from `ls backups/`. The archive contains private account credentials and tokens; handle it accordingly.

## Update from GitHub

The helper backs up runtime state first and refuses to update if Git has local changes:

```bash
cd "$HOME/GLORYX"
./gloryx.sh backup
./gloryx.sh status || true
 git status --short
./gloryx.sh update
./gloryx.sh restart
```

`update` performs `git pull --ff-only` and reinstalls requirements. It does not overwrite ignored runtime files. Review all Git changes and make an off-server backup before updating. For a private repository, ensure Git access is configured securely.

## Uninstallation

Stop the managed process and remove its optional service first. Keep a backup if needed:

```bash
cd "$HOME/GLORYX"
./gloryx.sh stop
./gloryx.sh backup
```

For systemd:

```bash
sudo systemctl disable --now gloryx.service
sudo rm -f /etc/systemd/system/gloryx.service
sudo systemctl daemon-reload
```

After confirming backups, remove the project directory manually. This also removes local runtime data and `.env`; do not run a recursive deletion command unless you have checked the exact path and no data is needed.

## Troubleshooting and deployment details

See [DEPLOYMENT.md](DEPLOYMENT.md) for the source audit and operating notes and [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for diagnosis steps.