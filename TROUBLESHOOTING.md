# GLORYX SSH terminal troubleshooting

There is no browser dashboard or inbound HTTP service in the supported architecture. Operate through SSH and use local terminal commands.

## Menu exits or password prompt fails

Use a real interactive TTY over SSH:

```bash
ssh -t USER@VPS_HOST
cd "$HOME/GLORYX"
./gloryx.sh interactive
```

Admin input is hidden. The default `sujon` works only if it is still the configured/stored admin password. Check `.env` privately; do not paste its contents into chat or tickets. Limit login attempts (the panel exits after three failures). If recovery is required, stop GLORYX and run `./gloryx.sh reset-admin`; it preserves other user records, updates `.env`, and makes a backup.

If `getpass` reports that input cannot be hidden, use a proper terminal session rather than a non-interactive shell or CI runner.

## Python not found / too old

```bash
command -v python3
python3 --version
```

Install Python 3.10+ plus `python3-venv` from the trusted OS repository. Do not replace the system Python executable.

## Install/venv/pip dependency failure

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip python3-dev build-essential libffi-dev libssl-dev
./install.sh
.venv/bin/python -m pip check
```

If pip reports a module is missing:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c 'import rich, aiohttp, httpx, requests, Crypto, google.protobuf, google_play_scraper, protobuf_decoder'
```

Use the virtual environment's Python/pip; do not use `sudo pip`.

## ModuleNotFoundError

Confirm the correct interpreter and dependency state:

```bash
cd "$HOME/GLORYX"
.venv/bin/python -m pip show rich aiohttp protobuf pycryptodome protobuf-decoder
.venv/bin/python -m pip install -r requirements.txt
```

## `gloryx.sh start` says process already running or not running

```bash
./gloryx.sh status
./gloryx.sh logs
```

The helper records a PID in `.gloryx.pid`. It checks process identity before stopping. If a stale PID remains, confirm `ps -p PID -o pid,cmd` shows no GLORYX process, then remove only the stale `.gloryx.pid` file. Do not use broad `pkill -f python` commands.

## Bot process crashes or stops

```bash
./gloryx.sh status || true
tail -n 120 logs/gloryx.log
.venv/bin/python -m pip check
.venv/bin/python -m py_compile *.py
```

Look for the first traceback/error. Common causes include unsupported Python, missing requirements, malformed `.env`, invalid account state, or external upstream failure. `./gloryx.sh start` uses saved accounts only; create accounts through the authenticated interactive menu first.

## Guest generation / clan lookup fails

These operations call existing external services. Check outbound DNS/network, upstream availability, credentials, region, and server compatibility. Failures can be caused by rate limits or protocol changes outside this VPS. Review `logs/gloryx.log` or the in-terminal event monitor. Do not report live-service success based on a successful menu action alone.

## Account or token not listed

The terminal view shows active in-memory state and saved account/team metadata. Check private files without printing token values into logs or shell history. Never paste account JSON or token cache contents into support requests. `Token management` prints masked identifiers and token-presence state, not token values.

## Permission denied

Run under an unprivileged deployment user and ensure it owns the project and data directories. Verify the path before changing ownership:

```bash
sudo chown -R "$USER":"$(id -gn)" "$HOME/GLORYX"
chmod 600 "$HOME/GLORYX/.env"
```

Do not run GLORYX as root.

## SSH disconnect / 24-7 process

`./gloryx.sh start` backgrounds headless autoload and writes `logs/gloryx.log`; it survives SSH disconnect but not machine reboot. For reboot recovery, use the optional systemd service in DEPLOYMENT.md if available. Otherwise use a provider-supported process manager. `tmux` preserves an interactive session across disconnection but not necessarily reboot.

## `systemctl` command not found

This host may not use systemd. Do not assume it exists. Use `./gloryx.sh start/status/stop/restart` or the provider's supported process supervisor. tmux/screen are suitable for interactive sessions but do not provide boot-time restart by themselves.

## Unexpected web/port concern

The supported `main.py` startup does not call `create_web_app()` or bind a port. No firewall rule or public HTTP address is required. Legacy web handlers remain in the code for compatibility but are not started by GLORYX's terminal entry point. If some unrelated service is listening, identify it before changing firewall/process state:

```bash
sudo ss -ltnp
```

## Git clone/update failure

Check repository URL and outbound GitHub connectivity. For private repos, configure SSH keys or another secure Git credential method; do not put tokens in a URL. Before updates:

```bash
./gloryx.sh backup
git status --short
./gloryx.sh update
```

The updater refuses a dirty working tree and uses fast-forward-only pulls. It preserves ignored runtime data and does not reset local changes.