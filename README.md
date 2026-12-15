# GLORYX

GLORYX is the branded control-panel experience for the existing Python game automation project. Existing protocol, account, team, clan, guest generation, rank, and bot worker modules remain in place; the web layer uses the existing aiohttp API.

## Repository audit / feature inventory

The supplied project was distributed as `SHAZZGUILDBOT.zip`. Its Python modules include `main.py` (runtime, CLI, web/API, account and bot workers), `br_engine.py` (game communication, BR/match/team protocol, token/device caches and worker logic), `guest_generator.py` (guest account generation), `homor_rudp.py` (RUDP and role/movement helpers), `message_ids.py` (message mapping), and generated protobuf modules (`StartMatch_pb2.py`, `data_pb2.py`, `infoClan_pb2.py`, `reqClan_pb2.py`, `thunderFF_pb2.py`). The existing API also covers authentication, user registration/password management, coupons, notices, account controls, teams/clans, logs, stats, and admin operations. Source was extracted unchanged except where stated below. The source bundle also contains local account/token/state data; keep it private and do not redistribute it.

## Install and run (Linux VPS)

Python 3.10+ is recommended. Use a virtual environment and install the runtime packages imported by the original source:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install aiohttp httpx requests pycryptodome protobuf google-play-scraper protobuf-decoder
```

Set a strong deployment-specific administrator password before launch. `sujon` is the requested initial default for a fresh installation only; do not expose it on an internet-facing server:

```sh
export ADMIN_PASSWORD='replace-with-a-long-unique-password'
python main.py
```

The existing launcher may enter its interactive account-creation flow; `python main.py --autoload` starts existing saved bot accounts instead. Keep the process supervised with `tmux`/`screen`, `nohup` plus a log file, or a process manager of your choice. Example:

```sh
nohup python -u main.py --autoload >> gloryx.log 2>&1 &
```

The aiohttp web server configuration is in `main.py` (default port 20000). Put it behind a TLS reverse proxy for remote access and firewall the application port to trusted sources. Never expose account JSON, token caches, or logs publicly. Back up those files securely before upgrades.

## Dashboard

Open `/login`. The GLORYX dashboard consumes the original stats/auth APIs and refreshes live state periodically. Existing bot controls and APIs remain in the backend; this UI iteration presents overview, accounts, teams/clans, activity, and the admin entry point. API capabilities without corresponding existing templates are not claimed as newly implemented UI controls.

## Security and deployment notes

- User account password hashes now use PBKDF2-HMAC-SHA256; legacy unsalted SHA-256 user hashes are upgraded after successful login.
- Existing admin account passwords are preserved rather than overwritten on every startup. A missing admin record is provisioned using `ADMIN_PASSWORD` (default `sujon`).
- Sessions have a 24-hour server-side lifetime and cookies remain HttpOnly.
- Set `ADMIN_PASSWORD` in the process environment, protect the bind port, use HTTPS, and maintain private backups.
- The imported legacy game client contains network/security-sensitive protocol code and at least one disabled TLS certificate-verification path in an account-generation helper. This requires a separate careful upstream/service compatibility review; do not use that helper over untrusted networks until verified. This UI change did not rewrite game protocol behavior.
- The bundled archive includes private runtime state and must not be shared. It is present in the source checkout as supplied; rotate any credentials/tokens represented in that data before using a public remote.

## Verification

`python -m py_compile *.py` validates syntax. Live game-server operations, account creation, protocol compatibility, TLS behavior, and end-to-end dashboard authorization require external services and credentials and are not asserted as tested here.
