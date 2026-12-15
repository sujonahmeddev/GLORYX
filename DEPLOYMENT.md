# GLORYX VPS deployment reference

This document records what was checked in the repository and how the deployment helpers behave. For the beginner install sequence, follow [README.md](README.md).

## Audited runtime configuration

| Item | Source-verified behavior |
|---|---|
| Entry point | `main.py`; normal start runs `asyncio.run(main())`. |
| Autoload switch | `--autoload` is checked in `main()` and loads saved teams/accounts. Without it, startup uses the existing interactive wizard. |
| Web framework | aiohttp; `create_web_app()` registers routes. `main()` starts an aiohttp TCP site before beginning the wizard/autoload flow. |
| Listener | `WEB_HOST`, default `0.0.0.0`; `WEB_PORT`, default `20000` (port can now be configured by environment). |
| Main web routes | `/`, `/login`, `/dashboard`, `/index`, `/admin-panel`, `/admin-panel/`; static `/assets/`. |
| API routes | `/api/ping`, `/api/stats`, `/api/state`, `/api/progress`, `/api/logs/clear`, `/api/create_team`, `/api/account/*`, `/api/teams`, `/api/team/delete`, `/api/clan/info`, `/api/auth/*`, `/api/user/*`, `/api/notices`, and `/api/admin/*`. The definitive registration list is `create_web_app()` in `main.py`. |
| Data paths | Files beside `main.py`: `accounts.json`, `token_cache.json`, `devices.json`, `glory.json`, `clan_history.json`, `clan_state.json`, `users.json`, `coupons.json`, `notices.json`; squad data under `teams/`. Do not publish them. |
| Env variables | `ADMIN_PASSWORD` (fallback `sujon`), `WEB_HOST` (fallback `0.0.0.0`), `WEB_PORT` (fallback `20000`), `AUTO_JOIN_CLAN_ID` (optional existing behavior). `gloryx.sh` exports `.env`; Python does not parse `.env` itself. |
| Logging | Existing application prints to stdout/stderr. `gloryx.sh start` appends to `logs/gloryx.log`; systemd example logs to its configured file/journal. No built-in log rotation was found. |
| Long-lived workers | Async account loops and squad supervisor; stop with Ctrl+C, `gloryx.sh stop`, or service manager. |

## Requirements and native packages

`requirements.txt` lists aiohttp, httpx, requests, pycryptodome, protobuf, google-play-scraper, protobuf-decoder, urllib3, and colorama. Install with the selected Python interpreter's pip inside `.venv`. Native TLS/crypto wheels are generally available; on a minimal image, `build-essential`, `python3-dev`, `libffi-dev`, and `libssl-dev` may be needed. `install.sh` can install those using apt when venv support is missing and privilege is available.

Python 3.10+ is the deployment target. Runtime import was not verified in the coding environment because dependencies were not installed there. Validate with:

```bash
.venv/bin/python -m pip check
.venv/bin/python -c 'import aiohttp, httpx, requests, Crypto, google_play_scraper, protobuf_decoder, google.protobuf; import main; print("imports OK")'
```

The import invokes module initialization (creates `teams/`, `assets/`, and `templates/` if absent); it does not start bot workers or game network tasks.

## Scripts

- `install.sh`: requires `python3`; verifies >=3.10; creates `.venv` only when absent; installs requirements; makes standard directories; copies `.env.example` only if `.env` is missing; does not write account JSON files.
- `gloryx.sh start`: runs a background `main.py --autoload`, appends stdout/stderr to `logs/gloryx.log`, stores the PID in `.gloryx.pid`, and refuses a second managed process.
- `gloryx.sh interactive`: execs `main.py` in the foreground for wizard setup. It does not use `--autoload`.
- `stop`, `restart`, `status`, `logs`: operate on the managed PID/log.
- `backup`: archives known data files if present, `.env`, and `teams/` to `backups/` with private file mode.
- `reset-admin`: only while stopped; prompts for a 12+ character password, backs up first, updates the `admin` user hash atomically, and leaves other user records intact. It does not change `ADMIN_PASSWORD` for `/api/admin/login`.
- `update`: creates a backup, refuses dirty Git worktrees, does fast-forward-only pull, and installs current requirements. It does not automatically restart; explicitly run `./gloryx.sh restart`.

The PID helper is intended for one operator and one process per checkout. For production reboot recovery, systemd is preferable when available. Do not mix systemd ownership with helper starts.

## HTTPS reverse proxy guidance

The application is plain HTTP. When proxying from Nginx/Caddy on the same VPS, set `WEB_HOST=127.0.0.1` in `.env` and bind the proxy upstream to `127.0.0.1:20000`. Configure proxy TLS and a trusted access policy, and block public access to the backend port. Confirm the proxy's forwarded headers behavior for your setup. Do not assume TLS alone fixes missing route authorization.

## Security findings and known limitations

- Account and token cache data is sensitive. Do not commit, serve, or publicly back it up.
- `SHAZZGUILDBOT.zip` is a supplied tracked archive which contains runtime data. Do not distribute it. Review and rotate any embedded tokens/credentials before publishing or deploying those values.
- The project has a legacy API surface; not every API endpoint is protected by login. Put the service behind a private network/access gateway and do not expose it publicly until route authorization, CSRF protections, login throttling, cookie policy, and security headers are comprehensively reviewed.
- A legacy account-generation request path uses disabled TLS certificate verification. Its upstream compatibility and security must be reviewed before use over untrusted networks.
- The starter password `sujon` is not safe for internet exposure. Set a unique password before starting. The implementation's admin credential is also used by a separate admin login endpoint; do not share it.
- Application state JSON writes are not a transactional database. Stop the process or take a consistent backup before restoring/replacing files.

## Verification status

Syntax compilation can be checked locally with `python -m py_compile *.py`. The current environment lacked `aiohttp`; consequently dependency-resolved imports, live startup, dashboard access, login, actual data persistence, game services, and full stop/restart behavior were not verified as part of this documentation pass. Run the commands in this file on a staged VPS before production.