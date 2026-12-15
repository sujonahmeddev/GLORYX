# GLORYX troubleshooting

Start with the managed status and recent application output:

```bash
cd "$HOME/GLORYX"
./gloryx.sh status
 tail -n 100 logs/gloryx.log
```

For continuous output use `./gloryx.sh logs` and press Ctrl+C to leave the viewer. For systemd use `sudo journalctl -u gloryx.service -n 100 --no-pager`.

## Python not found or too old

```bash
command -v python3
python3 --version
```

Install Python 3.10+ and the matching venv package using the distribution package manager. Ubuntu/Debian example:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip python3-dev
```

Do not replace `/usr/bin/python3` with a manually installed binary.

## venv creation fails

Install `python3-venv`. Then run `./install.sh` again. Existing `.venv` is reused rather than overwritten. If the environment is corrupted, preserve runtime JSON and `.env`, then deliberately remove/recreate only `.venv`:

```bash
cd "$HOME/GLORYX"
./gloryx.sh stop
mv .venv ".venv.old.$(date +%s)"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

## pip or dependency installation errors

Check network and package versions, then inspect pip's full error output:

```bash
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

On minimal Debian/Ubuntu systems install build prerequisites:

```bash
sudo apt install -y build-essential python3-dev libffi-dev libssl-dev
```

Do not install packages with system `pip` or `sudo pip`; use `.venv/bin/python -m pip`.

## `ModuleNotFoundError`

Ensure the virtual environment's Python is used and requirements were installed:

```bash
cd "$HOME/GLORYX"
.venv/bin/python -c 'import aiohttp, httpx, requests, Crypto, google.protobuf, google_play_scraper, protobuf_decoder'
.venv/bin/python -m pip show aiohttp protobuf pycryptodome protobuf-decoder
```

If a named distribution is absent, reinstall `-r requirements.txt`. In Python, the import name can differ from the pip package name (for example, `Crypto` comes from `pycryptodome`).

## Port already in use

Find the listener:

```bash
sudo ss -ltnp | grep ':20000'
```

Do not kill an unknown process. Stop the existing GLORYX instance with `./gloryx.sh stop` or its service manager. Alternatively change `WEB_PORT` in `.env` to a free port and restart; update reverse proxy and firewall settings to match.

## Dashboard does not open

1. Check `./gloryx.sh status` and `tail -n 100 logs/gloryx.log`.
2. Confirm `WEB_HOST` is correct and `WEB_PORT` matches the URL.
3. Test locally on the VPS: `curl -i http://127.0.0.1:20000/api/ping`.
4. Check firewall: `sudo ufw status` and your provider's network firewall.
5. If using a proxy with `WEB_HOST=127.0.0.1`, test the proxy and its upstream. The app is plain HTTP behind the proxy.
6. Do not expose the backend to the public internet while legacy API authorization gaps remain.

## Login fails

- The initial `admin` user is only provisioned with the configured `ADMIN_PASSWORD` when there is no existing `users.json` admin record. A pre-existing admin record is preserved; changing `.env` does not automatically replace its user password.
- Check that the wrapper loaded `.env`: `grep -n '^ADMIN_PASSWORD=' .env` (do not paste the output into support tickets) and check file permissions with `stat -c '%a %n' .env`.
- The requested fresh-install default is `sujon`, but use a unique configured value in production. A mismatch between admin user login and the separate admin endpoint may be due to pre-existing state or a changed environment value.
- Avoid deleting `users.json` to reset access; it can discard user records. Stop GLORYX and make a private backup before recovery. Use the existing account password-change functionality where possible. A manual reset process should be performed only by an authorized operator who understands the stored user data and current hashing format.

## Permission denied

Keep the project owned by the deployment account. Do not run the app as root. Fix project ownership only after verifying the path:

```bash
sudo chown -R "$USER":"$(id -gn)" "$HOME/GLORYX"
chmod 600 "$HOME/GLORYX/.env"
```

For systemd, confirm the configured `User=` can read code/config and write runtime JSON, logs, and teams data.

## Application crashes or immediately exits

```bash
./gloryx.sh status || true
tail -n 150 logs/gloryx.log
.venv/bin/python -m pip check
.venv/bin/python -m py_compile *.py
```

Look for a traceback and resolve the first exception. Common causes include missing dependencies, occupied port, unsupported Python, malformed `.env`, or unavailable upstream services. The interactive `main.py` mode needs a terminal; use `./gloryx.sh start` for autoload background operation.

## Git clone or update failure

Verify outbound connectivity and the repository URL. For private repo authentication, configure SSH keys or another GitHub-supported credential mechanism securely. Do not put a token in the clone URL. Before update, check local changes and back up data:

```bash
cd "$HOME/GLORYX"
./gloryx.sh backup
git status --short
```

The managed update intentionally refuses a dirty worktree and uses `git pull --ff-only`. Review and resolve local changes deliberately rather than resetting or force-pulling.

## Missing environment file or variables

Create the file without overwriting an existing one:

```bash
cd "$HOME/GLORYX"
cp -n .env.example .env
nano .env
chmod 600 .env
```

`gloryx.sh` sources the shell-style `.env`; directly executing Python does not. For direct launch, export variables in that shell with `set -a; . ./.env; set +a` first. If `ADMIN_PASSWORD` is absent, app fallback is `sujon`; do not deploy publicly with that default.

## VPS reboot stops GLORYX

`nohup` and a tmux session are not reboot services. On a systemd VPS, install and enable the unit in README's systemd section; check `systemctl status gloryx.service` and `journalctl`. In a restricted environment without systemd, use the provider's process supervisor or a user-level scheduler. The basic `gloryx.sh` helper does not install boot hooks.

## `systemctl: command not found`

The system may not use systemd or may be a restricted container. Do not install or assume systemd. Use `tmux`/`screen` for SSH-persistent sessions or the VPS provider's supported supervisor. Note that tmux/screen alone will not restart after machine reboot.

## Bot/game operations fail while dashboard works

The web process can start even when external game services, account credentials, or outbound routes are unavailable. Inspect logs and confirm service reachability, valid account data, and upstream compatibility. These operations were not verified by the deployment scripts. Do not disable certificate checks as a troubleshooting shortcut.
