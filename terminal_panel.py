"""Rich SSH control panel. All operations call the existing GLORYX backend."""
from __future__ import annotations

import asyncio
import hmac
import json
import os
import secrets
import shlex
import sys
import time
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

try:
    import termios
except ImportError:
    termios = None

GREEN = "#a5ff5f"
DIM = "#819087"
RED = "#ff6b67"


def console() -> Console:
    return Console(highlight=False)


async def _read(console_: Console, prompt: str, hidden: bool = False) -> str:
    console_.print(prompt, end=" ")
    fd = sys.stdin.fileno()
    old = None
    if hidden and termios is not None and os.isatty(fd):
        old = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        new[3] &= ~termios.ECHO
        termios.tcsetattr(fd, termios.TCSADRAIN, new)
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def readable():
        try:
            line = sys.stdin.readline()
            if not future.done():
                if line == "": future.set_exception(EOFError("terminal input closed"))
                else: future.set_result(line.rstrip("\r\n"))
        except Exception as exc:
            if not future.done(): future.set_exception(exc)

    try:
        loop.add_reader(fd, readable)
        return await future
    finally:
        loop.remove_reader(fd)
        if old is not None:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        if hidden: console_.print()


async def ask(prompt: str, c: Console, default: str | None = None) -> str:
    label = f"{prompt} [{default}]" if default not in (None, "") else prompt
    value = await _read(c, label)
    return default if value == "" and default is not None else value


async def integer(prompt: str, c: Console, default: int | None = None) -> int:
    while True:
        value = await ask(prompt, c, str(default) if default is not None else None)
        try: return int(value)
        except ValueError: c.print(f"[{RED}]Enter a whole number.[/]")


async def confirm(prompt: str, c: Console, default=False) -> bool:
    while True:
        answer = (await _read(c, f"{prompt} [{'Y/n' if default else 'y/N'}]")).strip().lower()
        if not answer: return default
        if answer in ("y", "yes"): return True
        if answer in ("n", "no"): return False
        c.print(f"[{DIM}]Enter y or n.[/]")


async def secret(prompt: str, c: Console) -> str:
    return await _read(c, prompt, hidden=True)


def banner(c: Console, app) -> None:
    count = sum(not t.done() for t in app.bot_state.account_workers.values())
    status = f"[bold {GREEN}]ACTIVE[/]" if count else f"[{DIM}]IDLE[/]"
    body = Text.assemble(("GLORYX CONTROL TERMINAL", "bold white"), ("  ·  ", DIM),
                         (f"Build {app.RELEASE_VERSION}", "white"), ("\nSSH TTY  ·  Bot service: ", DIM),
                         ("ACTIVE" if count else "IDLE", f"bold {GREEN if count else DIM}"),
                         (f"  ·  {count} worker(s)", "white"))
    c.print(Panel(Align.center(body), title=Text("♛ GLORYX", style=f"bold {GREEN}"),
                  border_style=GREEN, box=box.DOUBLE, padding=(1, 2)))


def menu(c: Console, items: list[tuple[str, str]]) -> None:
    t = Table(box=box.SIMPLE, show_header=False, expand=True, padding=(0, 1))
    t.add_column("#", style=f"bold {GREEN}", width=5); t.add_column("Action", style="white")
    for key, name in items: t.add_row(key, name)
    c.print(t)


def masked(uid) -> str:
    value = str(uid or "")
    return "…" + value[-4:] if len(value) > 4 else value


def accounts_table(c: Console, app) -> None:
    t = Table(title="Bot accounts", box=box.ROUNDED, border_style=GREEN, expand=True)
    for col in ("Name", "UID", "Region", "Status", "Level", "Matches"): t.add_column(col)
    for uid, a in app.bot_state.accounts.items():
        t.add_row(str(a.get("nickname") or "—"), masked(uid), str(a.get("region") or "—"),
                  str(a.get("status") or "IDLE"), str(a.get("level") or "—"),
                  str(a.get("matches_played", a.get("matches", 0))))
    if not app.bot_state.accounts:
        for a in _saved_accounts(app):
            t.add_row(str(a.get("name") or a.get("nickname") or "Saved account"), masked(a.get("uid")),
                      str(a.get("region") or "—"), "SAVED", str(a.get("level") or "—"), "—")
    if not app.bot_state.accounts and not _saved_accounts(app): t.add_row("No accounts", "—", "—", "—", "—", "—")
    c.print(t)


def _saved_accounts(app) -> list[dict]:
    try:
        with open(app.ACCOUNTS_FILE, encoding="utf-8") as f: data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError): return []


async def stop_workers(app, c: Console) -> None:
    tasks = [t for t in app.bot_state.account_workers.values() if not t.done()]
    for t in tasks: t.cancel()
    if tasks: await asyncio.gather(*tasks, return_exceptions=True)
    for record in app.bot_state.accounts.values():
        record["status"] = "STOPPED"; record["is_paused"] = False; record["active_matches"] = 0
    app.bot_state.account_workers.clear()
    app._WORKER_META.clear()
    c.print(f"[{GREEN}]Stopped {len(tasks)} bot worker(s).[/]")


async def restart_account(app, uid: str, c: Console) -> None:
    rec = app.bot_state.get_account(uid)
    if not rec: c.print(f"[{DIM}]Account is not active in memory.[/]"); return
    key = app.bot_state._resolve_uid(uid)
    auth = str(rec.get("auth_uid") or app.bot_state.game_to_auth_id.get(key) or uid)
    cred = app.bot_state.account_credentials.get(auth, {})
    password = str(cred.get("auth_password") or cred.get("password") or "")
    if not password:
        for row in _saved_accounts(app):
            if str(row.get("uid")) == auth or str(row.get("account_id")) == key:
                password = str(row.get("password") or ""); break
    old = app.bot_state.account_workers.pop(auth, None)
    if old and not old.done(): old.cancel(); await asyncio.gather(old, return_exceptions=True)
    if not password: c.print(f"[{RED}]No saved credential found; account data preserved.[/]"); return
    region = str(rec.get("region") or "BD"); clan = rec.get("clan_id"); group = rec.get("group_id") or "terminal"
    app._register_worker_meta(auth, password, region, clan, group)
    app.bot_state.account_workers[auth] = asyncio.create_task(
        app.br_engine.account_loop_guest(auth, password, region_override=region, clan_override=clan, group_id=group))
    c.print(f"[{GREEN}]Account worker restarted.[/]")


async def remove_account(app, uid: str) -> None:
    key = app.bot_state._resolve_uid(uid)
    ids = {uid, key, app.bot_state.game_to_auth_id.get(key), app.bot_state.auth_to_game_id.get(uid)}
    for item in ids:
        if not item: continue
        task = app.bot_state.account_workers.pop(item, None)
        if task and not task.done(): task.cancel(); await asyncio.gather(task, return_exceptions=True)
        app.bot_state.accounts.pop(item, None); app._WORKER_META.pop(str(item), None)
        app.cache_invalidate(item); app.br_engine.cache_invalidate(item)


async def account_menu(app, c: Console) -> None:
    while True:
        c.clear(); banner(c, app); accounts_table(c, app)
        menu(c, [("1", "Add account worker"), ("2", "Pause / resume account"),
                 ("3", "Refresh profile"), ("4", "Restart worker"),
                 ("5", "Stop worker and invalidate cached token"), ("0", "Back")])
        choice = await ask("Select", c)
        if choice == "0": return
        if choice == "1":
            uid = (await ask("Account UID", c)).strip(); pwd = (await secret("Account password (hidden)", c)).strip()
            region = (await ask("Region", c, "BD")).upper()
            if not uid or not pwd: c.print(f"[{RED}]UID and password are required.[/]"); continue
            if uid in app.bot_state.account_workers and not app.bot_state.account_workers[uid].done():
                c.print(f"[{DIM}]Worker already running.[/]"); continue
            app._register_worker_meta(uid, pwd, region, None, "terminal")
            app.bot_state.account_workers[uid] = asyncio.create_task(app.br_engine.account_loop_guest(uid, pwd, region_override=region))
            c.print(f"[{GREEN}]Account worker started.[/]")
        elif choice in ("2", "3", "4", "5"):
            uid = (await ask("UID or account ID", c)).strip()
            if choice == "2":
                if app.bot_state.get_account(uid):
                    c.print(f"[{GREEN}]{'Paused' if app.bot_state.toggle_pause(uid) else 'Resumed'}.[/]")
                else: c.print(f"[{DIM}]Account is not active.[/]")
            elif choice == "3":
                if app.bot_state.get_account(uid): await app.br_engine.refresh_account_profile(app.bot_state._resolve_uid(uid))
                else: c.print(f"[{DIM}]Account is not active.[/]")
            elif choice == "4": await restart_account(app, uid, c)
            elif await confirm(f"Stop worker/cache for {masked(uid)}? Saved account file will remain.", c):
                await remove_account(app, uid); c.print(f"[{GREEN}]Worker stopped; saved data preserved.[/]")


async def guest_generation(app, c: Console) -> None:
    c.print(Panel("Uses the original guest generator and saves a squad. Requires upstream service access.", title="Guest generation", border_style=GREEN))
    region = (await ask("Region", c, "BD")).upper()
    count = max(1, min(4, await integer("Number of accounts (1-4)", c, 4)))
    clan = (await ask("Clan ID (blank to skip)", c, "")).strip()
    if await confirm(f"Generate {count} account(s) for {region}?", c):
        result = await app.create_four_accounts(region, clan, count)
        c.print(f"[{GREEN if result else RED}]Generator returned {len(result)} account(s).[/]")


async def legacy_wizard(app, c: Console) -> int:
    """Retain the original verified account wizard as a terminal action."""
    if app.bot_state.account_workers:
        if not await confirm("Stop current workers before running the blocking legacy wizard?", c, True): return 0
        await stop_workers(app, c)
    result, extra = app._mini_terminal_wizard()
    if result == "SKIP":
        rows = extra
        failed = set()
    elif result:
        rows = result; failed = extra
    else:
        c.print(f"[{DIM}]Wizard produced no accounts.[/]"); return 0
    started = 0
    for i, a in enumerate(rows):
        uid = str(a.get("uid", "")).strip(); pwd = str(a.get("password", "")).strip()
        if not uid or not pwd: continue
        region = str(a.get("region") or "BD"); group = f"squad_{i // 4 + 1}"
        clan = str(a.get("clan_id") or "")
        fallback = clan if uid in failed else None
        account_id = str(a.get("account_id") or uid)
        app._register_worker_meta(uid, pwd, region, clan or None, group)
        app.bot_state.register_account(uid=account_id, nickname=str(a.get("name") or f"bot_{uid[-4:]}"),
                                       region=region, auth_uid=uid, group_id=group, clan_id=clan)
        app.bot_state.update_status(account_id, "CONNECTING", 0)
        app.bot_state.account_workers[uid] = asyncio.create_task(
            app.br_engine.account_loop_guest(uid, pwd, region_override=region,
                                             clan_override=fallback, group_id=group))
        started += 1
    c.print(f"[{GREEN}]Started {started} legacy-wizard worker(s).[/]")
    return started


async def teams_menu(app, c: Console) -> None:
    teams = app.load_all_team_files()
    table = Table(title="Saved squads / clans", box=box.ROUNDED, border_style=GREEN)
    for col in ("Group", "Clan ID", "Region", "Accounts"): table.add_column(col)
    for row in teams: table.add_row(str(row.get("group_id") or "—"), str(row.get("clan_id") or "—"), str(row.get("region") or "—"), str(len(row.get("accounts", []))))
    if not teams: table.add_row("No saved squads", "—", "—", "0")
    c.print(table)
    menu(c, [("1", "Refresh clan info"), ("2", "Generate guest squad / clan group"), ("3", "Delete saved squad file"), ("0", "Back")])
    choice = await ask("Select", c)
    if choice == "1":
        clan = (await ask("Clan ID", c)).strip(); region = (await ask("Region", c, "BD")).upper()
        if clan:
            info = await app.fetch_clan_info_live(clan, region=region, force=True)
            keep = {k: info[k] for k in ("clan_name", "level", "member_count", "capacity", "total_glory", "weekly_glory", "slogan") if k in info}
            c.print_json(data=keep)
    elif choice == "2": await guest_generation(app, c)
    elif choice == "3":
        gid = (await ask("Exact group ID", c)).strip(); path = None; record = None
        for name in os.listdir(app.TEAMS_DIR) if os.path.isdir(app.TEAMS_DIR) else []:
            if not name.startswith("group_") or not name.endswith(".json"): continue
            candidate = Path(app.TEAMS_DIR) / name
            try: row = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError): continue
            if str(row.get("group_id")) == gid: path, record = candidate, row; break
        if path and await confirm(f"Delete saved squad {gid}? Account file remains.", c):
            for row in record.get("accounts", []): await remove_account(app, str(row.get("uid") or row.get("account_id") or ""))
            path.unlink(); c.print(f"[{GREEN}]Saved squad file deleted.[/]")
        elif not path: c.print(f"[{DIM}]No matching group.[/]")


async def tokens_menu(app, c: Console) -> None:
    rows = app._load_token_cache()
    t = Table(title="Cached sessions · token values hidden", box=box.ROUNDED, border_style=GREEN)
    t.add_column("UID"); t.add_column("Token present")
    for uid, value in rows.items(): t.add_row(masked(uid), "yes" if value.get("token") or value.get("jwt_token") else "no")
    if not rows: t.add_row("No entries", "—")
    c.print(t); menu(c, [("1", "Invalidate one token"), ("2", "Invalidate all"), ("0", "Back")])
    choice = await ask("Select", c)
    if choice == "1":
        uid = (await ask("UID", c)).strip()
        if uid: app.cache_invalidate(uid); app.br_engine.cache_invalidate(uid); c.print(f"[{GREEN}]Cached token invalidated.[/]")
    elif choice == "2" and await confirm("Invalidate all runtime token cache entries?", c):
        for uid in rows: app.cache_invalidate(uid); app.br_engine.cache_invalidate(uid)
        c.print(f"[{GREEN}]Token cache invalidated.[/]")


def log_table(app) -> Table:
    errors = sum(str(x.get("level", "")).lower() == "error" for x in app.bot_state.logs)
    t = Table(box=box.SIMPLE, expand=True, title=f"Activity · {errors} error(s)")
    t.add_column("Time", style=DIM); t.add_column("Level"); t.add_column("Event")
    for row in app.bot_state.logs[-20:]: t.add_row(str(row.get("time") or ""), str(row.get("level") or "info"), str(row.get("message") or "")[:220])
    if not app.bot_state.logs: t.add_row("—", "info", "Waiting for events")
    return t


async def logs_menu(app, c: Console) -> None:
    if await confirm("Live monitor for 60 seconds? Ctrl+C returns to menu.", c, True):
        try:
            with Live(log_table(app), console=c, refresh_per_second=2) as live:
                for _ in range(60): await asyncio.sleep(1); live.update(log_table(app))
        except KeyboardInterrupt: pass
    c.print(log_table(app))
    if await confirm("Clear in-memory activity log?", c): app.bot_state.logs.clear()


def write_env(path: Path, key: str, value: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    setting = f"{key}={shlex.quote(value)}"
    for i, line in enumerate(lines):
        if line.startswith(key + "="): lines[i] = setting; break
    else: lines.append(setting)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8"); os.chmod(path, 0o600)


async def config_menu(app, c: Console) -> None:
    c.print(Panel(f"Admin password: [dim]configured (hidden)[/]\nAUTO_JOIN_CLAN_ID: {os.getenv('AUTO_JOIN_CLAN_ID') or 'not set'}\nMode: terminal-only, no HTTP listener", title="Configuration", border_style=GREEN))
    menu(c, [("1", "Set optional AUTO_JOIN_CLAN_ID"), ("2", "Change admin password"), ("0", "Back")])
    choice = await ask("Select", c); path = Path(app.CURRENT_DIR) / ".env"
    if choice == "1":
        value = (await ask("Clan ID (blank clears)", c, "")).strip(); write_env(path, "AUTO_JOIN_CLAN_ID", value)
        if value: os.environ["AUTO_JOIN_CLAN_ID"] = value
        else: os.environ.pop("AUTO_JOIN_CLAN_ID", None)
        c.print(f"[{GREEN}]Saved configuration.[/]")
    elif choice == "2":
        one = await secret("New password (12+ characters)", c); two = await secret("Repeat password", c)
        if len(one) < 12 or not hmac.compare_digest(one, two): c.print(f"[{RED}]Passwords must match and be at least 12 characters.[/]"); return
        write_env(path, "ADMIN_PASSWORD", one); app.ADMIN_PASSWORD = one
        users = app.load_users()
        if isinstance(users.get("admin"), dict): users["admin"]["password"] = app._hash_password(one); app.save_users(users)
        c.print(f"[{GREEN}]Updated password/hash; .env mode is 600.[/]")


async def admin_menu(app, c: Console) -> None:
    while True:
        c.clear(); banner(c, app)
        menu(c, [("1", "List users/credits"), ("2", "Add user credits"), ("3", "Create coupon"),
                 ("4", "List coupons"), ("5", "Create notice"), ("6", "List notices"),
                 ("7", "Register user"), ("8", "Redeem coupon for user"), ("9", "Start user's guild squad"),
                 ("10", "View user's guild history"), ("11", "Dismiss notice by ID"), ("0", "Back")])
        choice = await ask("Admin", c)
        if choice == "0": return
        if choice == "1":
            t = Table(title="Users"); t.add_column("Name"); t.add_column("Credits")
            for n, u in app.load_users().items(): t.add_row(n, str(u.get("credits", 0)))
            c.print(t)
        elif choice == "2":
            name = (await ask("Username", c)).strip().lower(); amount = await integer("Credit adjustment", c)
            users = app.load_users()
            if name not in users: c.print(f"[{RED}]User not found.[/]")
            else: users[name]["credits"] = int(users[name].get("credits", 0)) + amount; app.save_users(users); c.print(f"[{GREEN}]Credits updated.[/]")
        elif choice == "3":
            credits = await integer("Coupon credits", c, 50)
            if credits <= 0: c.print(f"[{RED}]Credits must be positive.[/]"); continue
            code = "GLORYX-" + secrets.token_hex(4).upper(); coupons = app.load_coupons()
            coupons[code] = {"credits": credits, "created": time.time(), "used_by": None}; app.save_coupons(coupons)
            c.print(f"Coupon created: [bold {GREEN}]{code}[/] ({credits} credits)")
        elif choice == "4":
            t = Table(title="Coupons"); t.add_column("Code"); t.add_column("Credits"); t.add_column("Redeemed")
            for code, row in app.load_coupons().items(): t.add_row(code, str(row.get("credits", 0)), str(bool(row.get("used_by"))))
            c.print(t)
        elif choice == "5":
            title = (await ask("Notice title", c)).strip(); msg = (await ask("Notice message", c)).strip()
            if title and msg:
                items = app.load_notices(); items.append({"id": secrets.token_hex(6), "title": title, "message": msg, "active": True, "created": time.time()}); app.save_notices(items)
                c.print(f"[{GREEN}]Notice saved.[/]")
        elif choice == "6":
            for item in app.load_notices(): c.print(f"{item.get('id')} · {item.get('title')}: {item.get('message')}")
        elif choice == "7":
            name = (await ask("New username", c)).strip().lower()
            pwd = await secret("User password (12+ chars)", c)
            users = app.load_users()
            if not name or len(pwd) < 12 or name in users:
                c.print(f"[{RED}]Username exists/invalid or password too short.[/]")
            else:
                users[name] = {"password": app._hash_password(pwd), "is_admin": False, "credits": 20,
                               "guilds": [], "created": time.time()}
                app.save_users(users); c.print(f"[{GREEN}]User registered with starter credits.[/]")
        elif choice == "8":
            name = (await ask("Username", c)).strip().lower()
            code = (await ask("Coupon code", c)).strip().upper()
            users = app.load_users(); coupons = app.load_coupons()
            matching_code = next((key for key in coupons if key.upper() == code), None)
            if name not in users or matching_code is None or coupons[matching_code].get("used_by"):
                c.print(f"[{RED}]User or unused coupon not found.[/]")
            else:
                added = int(coupons[matching_code].get("credits", 0)); coupons[matching_code]["used_by"] = name
                coupons[matching_code]["used_at"] = time.time(); users[name]["credits"] = int(users[name].get("credits", 0)) + added
                app.save_coupons(coupons); app.save_users(users); c.print(f"[{GREEN}]Redeemed {added} credits for {name}.[/]")
        elif choice == "9":
            name = (await ask("Username", c)).strip().lower()
            clan = (await ask("Clan ID", c)).strip(); count = max(1, await integer("Bot count", c, 4))
            region = (await ask("Region", c, "BD")).upper(); users = app.load_users()
            if not clan or name not in users or int(users[name].get("credits", 0)) < count:
                c.print(f"[{RED}]Unknown user, missing clan ID, or insufficient credits.[/]")
            elif await confirm(f"Spend {count} credits and create guild squad?", c):
                users[name]["credits"] -= count
                users[name].setdefault("guilds", []).append({"guild_id": clan, "clan_id": clan, "count": count, "region": region, "at": time.time()})
                app.save_users(users)
                result = await app.create_four_accounts(region, clan, count, owner_username=name)
                c.print(f"[{GREEN if result else RED}]Guild generation returned {len(result)} account(s).[/]")
        elif choice == "10":
            name = (await ask("Username", c)).strip().lower(); user = app.load_users().get(name)
            if not user: c.print(f"[{RED}]User not found.[/]")
            else:
                t = Table(title=f"Guild history · {name}"); t.add_column("Clan"); t.add_column("Region"); t.add_column("Count"); t.add_column("Created")
                teams = app.load_all_team_files()
                for row in sorted(user.get("guilds", []), key=lambda x: x.get("at", 0), reverse=True):
                    clan = str(row.get("clan_id") or row.get("guild_id") or "")
                    current = sum(len(x.get("accounts", [])) for x in teams if str(x.get("clan_id")) == clan)
                    t.add_row(clan, str(row.get("region") or "—"), f"{row.get('count', 0)} · current {current}", time.strftime("%Y-%m-%d %H:%M", time.localtime(row.get("at", 0))))
                c.print(t)
        elif choice == "11":
            notices = app.load_notices()
            for item in notices: c.print(f"{item.get('id')} · {item.get('title')}")
            nid = (await ask("Notice ID to dismiss", c)).strip()
            app.save_notices([n for n in notices if n.get("id") != nid]); c.print(f"[{GREEN}]Notice removed if that ID existed.[/]")


async def authenticate(app, c: Console) -> bool:
    users = app.load_users(); record = users.get("admin", {}) if isinstance(users, dict) else {}
    for attempt in range(3):
        supplied = await secret("GLORYX administrator password", c)
        hash_ok = bool(record and app._verify_password(supplied, str(record.get("password", ""))))
        configured_ok = bool(supplied) and hmac.compare_digest(supplied.encode(), str(app.ADMIN_PASSWORD).encode())
        if hash_ok or configured_ok:
            # The protected environment setting is also a recovery credential. Re-sync
            # the PBKDF2 user record so future logins use the current configured value.
            if configured_ok and not hash_ok and isinstance(record, dict):
                record["password"] = app._hash_password(supplied)
                users["admin"] = record
                app.save_users(users)
            c.print(f"[{GREEN}]Administrator authenticated.[/]"); return True
        c.print(f"[{RED}]Authentication failed ({attempt + 1}/3).[/]")
    c.print(f"[{DIM}]If the configured password is unavailable, exit and run ./gloryx.sh reset-admin from the project shell.[/]")
    return False


async def run_terminal_panel(app) -> None:
    c = console(); c.clear(); banner(c, app)
    if not await authenticate(app, c): return
    supervisor = None
    if app.bot_state.account_workers: supervisor = asyncio.create_task(app._squad_supervisor_loop())
    try:
        while True:
            c.clear(); banner(c, app)
            menu(c, [("1", "Start bots from saved accounts"), ("2", "Stop bot workers"), ("3", "Restart bots"),
                     ("4", "Account management"), ("5", "Guest generation"), ("6", "Teams / clans"),
                     ("7", "BR rank status"), ("8", "Token management"), ("9", "Live logs / errors"),
                     ("10", "Configuration"), ("11", "Admin tools"), ("12", "Legacy verified account setup wizard"), ("0", "Exit")])
            choice = await ask("Select", c)
            if choice == "0":
                if app.bot_state.account_workers and not await confirm("Stop active workers and exit?", c, True): continue
                return
            if choice == "1":
                count = await app._load_and_start_existing_bots()
                c.print(f"[{GREEN if count else DIM}]Loaded {count} saved worker(s).[/]")
                if count and (supervisor is None or supervisor.done()): supervisor = asyncio.create_task(app._squad_supervisor_loop())
            elif choice == "2":
                if supervisor: supervisor.cancel(); await asyncio.gather(supervisor, return_exceptions=True); supervisor = None
                await stop_workers(app, c)
            elif choice == "3":
                if supervisor: supervisor.cancel(); await asyncio.gather(supervisor, return_exceptions=True); supervisor = None
                await stop_workers(app, c); count = await app._load_and_start_existing_bots()
                c.print(f"[{GREEN if count else DIM}]Restarted {count} saved worker(s).[/]")
                if count: supervisor = asyncio.create_task(app._squad_supervisor_loop())
            elif choice == "4": await account_menu(app, c)
            elif choice == "5": await guest_generation(app, c)
            elif choice == "6": await teams_menu(app, c)
            elif choice == "7":
                accounts_table(c, app); c.print(f"Matches started: {app.bot_state.matches_started} · Glory: {app._load_glory()} · BR concurrency: {app.br_engine.MAX_CONCURRENT_MATCHES}")
                await ask("Enter to continue", c, "")
            elif choice == "8": await tokens_menu(app, c)
            elif choice == "9": await logs_menu(app, c)
            elif choice == "10": await config_menu(app, c)
            elif choice == "11":
                if await authenticate(app, c): await admin_menu(app, c)
            elif choice == "12":
                count = await legacy_wizard(app, c)
                if count and (supervisor is None or supervisor.done()): supervisor = asyncio.create_task(app._squad_supervisor_loop())
            else: c.print(f"[{RED}]Select a listed number.[/]")
            if app.bot_state.account_workers and (supervisor is None or supervisor.done()):
                supervisor = asyncio.create_task(app._squad_supervisor_loop())
    finally:
        if supervisor: supervisor.cancel(); await asyncio.gather(supervisor, return_exceptions=True)
        if app.bot_state.account_workers: await stop_workers(app, c)
