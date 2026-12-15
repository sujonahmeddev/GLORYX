# GLORYX · SSH Control Terminal

GLORYX is operated entirely from an interactive SSH terminal. The normal launch presents a premium black/neon-green Rich menu for bot, account, guest generation, squad/clan, BR status, token-cache, logs, configuration, and admin tasks. **The application does not start an HTTP server, browser dashboard, or web listener. No inbound application port or firewall opening is required.**

## Preserved backend capabilities

The existing automation modules and integrations remain in the repository: `main.py`, `br_engine.py`, `guest_generator.py`, `homor_rudp.py`, `message_ids.py`, and generated protobuf modules. The terminal controls delegate to their existing account workers, guest generator, token caches, clan fetch, and squad storage. BR/rank automation continues inside the existing worker implementation. Legacy aiohttp route handlers are retained for compatibility, but `main()` does not create or bind an aiohttp site. The old HTML/CSS files remain unused assets; they are not served.

Terminal choices are actual operations, not simulated success messages. Account removal stops/invalidate the in-memory worker/cache but intentionally leaves account records on disk. Guest generation and live clan lookups require the original upstream game services and valid network access.

## Requirements

- Ubuntu/Debian recommended; other Linux systems are possible if Python and dependencies can be installed.
- Python 3.10 or newer (Python 3.11/3.12 recommended).
- A POSIX-compatible SSH terminal with interactive TTY support. Rich adapts to terminal width and resize.
- VPS guideline: 2 vCPU / 2 GB RAM for a small fleet; more resources may be needed as bots/squads increase. These are estimates, not tested minimums.
- Outbound access to the upstream services is required. No inbound GLORYX port is used.

## Install on a fresh Ubuntu/Debian VPS

Connect over SSH, then copy/paste:

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y git ca-certificates python3 python3-venv python3-pip python3-dev build-essential libffi-dev libssl-dev tmux
cd "$HOME"
git clone https://github.com/sujonahmeddev/GLORYX.git
cd "$HOME/GLORYX"
chmod +x install.sh gloryx.sh
./install.sh
cp -n .env.example .env
nano .env
chmod 600 .env
```

Set `ADMIN_PASSWORD` in `.env` to a long unique password before first use. Keep `.env` private. `install.sh` creates `.venv` if needed, installs `requirements.txt`, and does not overwrite existing runtime data or `.env`.

## Start the terminal control panel

```bash
cd "$HOME/GLORYX"
./gloryx.sh interactive
```

Enter the admin password when prompted (input is hidden). The numbered menu provides:

1. Start bot workers from saved accounts/team files
2. Stop workers gracefully
3. Restart workers
4. Account management: add, pause/resume, refresh, restart, remove worker/cache
5. Guest account generation using the existing generator
6. View saved squads and clans; refresh clan info; create guest squad/clan group
7. BR worker/rank status
8. Token-cache management (values are never printed)
9. Live activity/error view
10. Secure configuration management
11. Admin tools: user registration/credits, coupon creation/redemption, guild start/history, and notices
12. The original verified account-setup wizard (retained as a terminal menu action)

The team menu can delete a saved squad file after confirmation; account records in `accounts.json` are retained. Use `0` to exit. Ctrl+C requests a graceful stop. If bot workers are active when exiting, they are cancelled and awaited. Terminal resizing is handled by Rich; reconnect with SSH and run the command again if your terminal disconnects.

If you directly run Python rather than the wrapper, load `.env` into the current shell first:

```bash
cd "$HOME/GLORYX"
set -a
. ./.env
set +a
.venv/bin/python main.py
```

## Run bots 24/7 without an interactive menu

First use `./gloryx.sh interactive` to authenticate and create/configure saved accounts. Then start the supervised headless autoload worker:

```bash
cd "$HOME/GLORYX"
./gloryx.sh start
./gloryx.sh status
./gloryx.sh logs
```

The background service uses `main.py --autoload`; it loads existing saved team/account data and runs the supervisor without opening a listener. To stop/restart:

```bash
./gloryx.sh stop
./gloryx.sh restart
```

`./gloryx.sh logs` follows `logs/gloryx.log`; press Ctrl+C to exit the log viewer. `nohup` background startup survives SSH disconnection but does not restart after VPS reboot. See [DEPLOYMENT.md](DEPLOYMENT.md) for tmux and optional systemd setup. Do not run two supervisors for the same project directory.

## Configuration and admin security

Supported environment settings are in `.env.example`:

- `ADMIN_PASSWORD`: initial admin password (`sujon` if unset). First admin authentication provisions the local admin record with a PBKDF2 password hash. If the record predates the current configured value, the protected configured password is accepted once and the hash is synchronized. The old installer placeholder `change-this-before-deployment` is treated as unset for compatibility.
- `AUTO_JOIN_CLAN_ID`: optional existing squad replacement clan behavior.

The terminal panel verifies the stored admin password hash and prompts without echo. Change the password through menu option 10; the `.env` file is kept mode `600`. Recovery: stop the process and run `./gloryx.sh reset-admin`; it makes a private backup, reads a replacement password without echo, updates the PBKDF2 hash and protected `.env` value, and preserves other user records. Never remove `users.json` to reset access.

## Data and backups

Private runtime files beside `main.py` can include `accounts.json`, `token_cache.json`, `devices.json`, `glory.json`, clan history/state, `users.json`, coupons/notices, and `teams/`. They may contain account credentials, tokens, or user data. Back up with:

```bash
cd "$HOME/GLORYX"
./gloryx.sh backup
ls -lh backups/
```

Store archives securely off-VPS. Do not commit or publicly upload runtime files or `.env`. See deployment docs for restore/update commands.

## Important security note

The source bundle contains a tracked ZIP archive with private runtime data. Do not redistribute it; rotate any embedded credentials/tokens before public distribution. The original legacy API code has security concerns, including endpoints that are not comprehensively protected and an upstream path with TLS verification disabled. The application no longer binds a web port, but keep runtime data private and review those issues before repurposing/exposing legacy API handlers.

## Docs and verification

- [DEPLOYMENT.md](DEPLOYMENT.md): VPS, systemd/tmux, backups, updates, operating reference.
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md): practical diagnosis.
- `requirements.txt`: Python packages.

Syntax, imports, shell scripts, and local terminal operations should be tested after installation. External game services and live guest generation cannot be validated without the corresponding upstream access and account conditions.