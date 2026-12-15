# GLORYX terminal deployment reference

GLORYX is an SSH/TTY application. `main()` uses the Rich control terminal interactively or runs bot workers headlessly with `--autoload`. It **does not start an HTTP server**; do not open an inbound app port or configure a web reverse proxy. Legacy aiohttp handlers and old templates remain in source for compatibility but are not launched or served by the supported entry points.

## Source-audited runtime

| Area | Verified details |
|---|---|
| Interactive entry | `python main.py` / `./gloryx.sh interactive` imports `terminal_panel.py`, asks for admin authentication with hidden input, and displays the numbered terminal menu, including user/coupon/notice operations and the original verified account wizard. |
| Headless entry | `python main.py --autoload` loads saved team/account records and runs workers plus the squad supervisor without prompting or opening a socket. |
| Management | `gloryx.sh start|stop|restart|status|logs|backup|reset-admin|update`; helper uses a managed PID file and one log file. |
| Runtime/backend | `br_engine.py` has account/game workers and BR match logic; `guest_generator.py` contains account generation; `homor_rudp.py` provides RUDP helpers; `message_ids.py` and protobuf modules remain intact. |
| Persistent data | Runtime JSON beside `main.py`: accounts, token/device caches, glory, clan state/history, users, coupons, notices; squad JSON under `teams/`. Treat all as private. |
| Supported environment | `ADMIN_PASSWORD` and optional existing `AUTO_JOIN_CLAN_ID`. `.env` is exported by `gloryx.sh`; the Python interpreter does not parse dotenv syntax itself. |
| Python packages | `requirements.txt` includes existing network/crypto/protobuf dependencies plus Rich for the terminal panel. |
| Logs | Application output is stdout/stderr. Helper redirects headless process output to `logs/gloryx.log`. No rotating file handler is implemented. |
| Network | No inbound listener from supported launch commands. Outbound upstream game/API calls remain part of the original functions. |

## Installation and operation

Use README for the full Ubuntu/Debian copy-and-paste setup. Short path:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip python3-dev build-essential libffi-dev libssl-dev tmux
cd "$HOME"
git clone https://github.com/sujonahmeddev/GLORYX.git
cd "$HOME/GLORYX"
chmod +x install.sh gloryx.sh
./install.sh
cp -n .env.example .env
nano .env
chmod 600 .env
./gloryx.sh interactive
```

The `install.sh` script checks Python 3.10+, creates `.venv` only when missing, installs dependencies, creates local directories, and copies `.env.example` only when no `.env` exists. It does not overwrite accounts or tokens.

## Background operation / service lifecycle

For one checkout, use only one process manager:

```bash
./gloryx.sh start       # nohup + main.py --autoload
./gloryx.sh status
./gloryx.sh logs        # follow; Ctrl+C ends viewer only
./gloryx.sh stop
./gloryx.sh restart
```

To persist an interactive session across SSH disconnects, use `tmux`:

```bash
tmux new -s gloryx
cd "$HOME/GLORYX"
./gloryx.sh interactive
```

Detach via Ctrl+B then D; reconnect with `tmux attach -t gloryx`. This does not normally relaunch after reboot.

### Optional systemd for headless autoload

Only use when `systemctl` exists. Create the log directory first. Use a dedicated unprivileged account in production; this example uses the current account for simplicity:

```bash
cd "$HOME/GLORYX"
sudo tee /etc/systemd/system/gloryx.service >/dev/null <<EOF
[Unit]
Description=GLORYX headless bot workers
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

```bash
sudo systemctl stop gloryx.service
sudo systemctl restart gloryx.service
sudo journalctl -u gloryx.service -n 100 --no-pager
```

Do not also use `./gloryx.sh start` when systemd owns this process. If systemd is unavailable, use the helper or a provider-supported supervisor; do not install systemd into a restricted container just for GLORYX.

## Config and admin authentication

`ADMIN_PASSWORD` defaults to requested initial value `sujon` only when not configured. A fresh `users.json` admin record is provisioned on first terminal authentication and stores PBKDF2-HMAC-SHA256. Existing user records are preserved. Use a unique password in `.env` and protect it:

```bash
chmod 600 .env
```

Menu option 10 changes the admin password, updates the stored hash, and writes the supported setting to `.env`. Recovery after stopping the process:

```bash
./gloryx.sh stop
./gloryx.sh reset-admin
```

The reset helper backs up first, reads the new value without echo, writes the PBKDF2 hash and `ADMIN_PASSWORD` into the mode-600 `.env`, and retains other users. The menu accepts a terminal TTY; headless autoload does not request a password because it is not an interactive control session.

## Backups, restore, and safe update

Backup known runtime JSON, `.env`, and `teams/`:

```bash
./gloryx.sh backup
ls -lh backups/
```

Keep backup files private and off-host copies encrypted. Restore only after stopping GLORYX and taking a second backup. Replace the example archive name with the exact filename:

```bash
./gloryx.sh stop
./gloryx.sh backup
tar -xzf backups/gloryx-YYYYMMDDTHHMMSSZ.tar.gz -C "$HOME/GLORYX"
chmod 600 .env
./gloryx.sh start
```

Update checks for a clean worktree, backs up, performs a fast-forward-only pull, and installs requirements. Review changes and restart deliberately:

```bash
./gloryx.sh backup
git status --short
./gloryx.sh update
./gloryx.sh restart
```

## Security and limitations

- There is no supported HTTP listener and thus no inbound firewall rule or dashboard URL.
- The runtime data/ZIP archive contains sensitive user data. Keep private, do not commit new credentials, and rotate any exposed tokens before deployment.
- Legacy aiohttp routes remain in the code but are not bound by `main()`. Do not create a custom server around them without a complete auth/CSRF/security review.
- Existing legacy upstream code includes disabled TLS certificate verification in an account-generation path. Do not use that flow on untrusted networks until reviewed.
- The terminal menu is an operator console, not multi-user remote admin auth. Restrict SSH keys, user accounts, and sudo access.

## Tests and unverified operations

Syntax/imports, Rich menu functions, filesystem changes, and local worker lifecycle can be checked in a dependency-installed environment. Live game sessions, guest registration, external clan data, protocol behavior against current servers, and reboot recovery on a real VPS depend on upstream services and deployment details and must be tested there. No functionality should be described as live-service verified without that test.