#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
PIDFILE="$ROOT/.gloryx.pid"
LOGFILE="$ROOT/logs/gloryx.log"
PYTHON="$ROOT/.venv/bin/python"
mkdir -p "$ROOT/logs" "$ROOT/backups"

load_env(){
  if [[ -f "$ROOT/.env" ]]; then
    if [[ "$(stat -c '%a' "$ROOT/.env" 2>/dev/null || stat -f '%Lp' "$ROOT/.env" 2>/dev/null || echo 600)" != 600 ]]; then
      printf 'WARNING: restrict .env permissions with chmod 600 .env\n' >&2
    fi
    set -a
    # .env must be a trusted shell-style KEY=value file; never source an untrusted file.
    # shellcheck disable=SC1091
    . "$ROOT/.env"
    set +a
  fi
}
valid_pid(){
  [[ -f "$PIDFILE" ]] || return 1
  local p cmd
  p=$(cat "$PIDFILE")
  [[ "$p" =~ ^[0-9]+$ ]] && kill -0 "$p" 2>/dev/null || return 1
  if [[ -r "/proc/$p/cmdline" ]]; then
    cmd=$(tr '\0' ' ' < "/proc/$p/cmdline")
    [[ "$cmd" == *"$ROOT/main.py"* ]] || return 1
  fi
  return 0
}
usage(){ echo "Usage: ./gloryx.sh {interactive|console|start|stop|restart|status|logs|backup|reset-admin|update|help}"; echo "interactive/console opens the SSH menu; start runs headless saved-account workers. No HTTP port is opened."; }

case "${1:-}" in
  start)
    [[ -x "$PYTHON" ]] || { echo 'Missing .venv. Run ./install.sh first.' >&2; exit 1; }
    load_env
    if valid_pid; then echo "GLORYX already running (PID $(cat "$PIDFILE"))."; exit 0; fi
    rm -f "$PIDFILE"
    nohup "$PYTHON" -u "$ROOT/main.py" --autoload >>"$LOGFILE" 2>&1 </dev/null &
    pid=$!
    printf '%s\n' "$pid" > "$PIDFILE"
    sleep 2
    if kill -0 "$pid" 2>/dev/null; then echo "GLORYX headless workers started (PID $pid; no HTTP listener); log: $LOGFILE"; else rm -f "$PIDFILE"; echo 'GLORYX failed to start. Check logs:' >&2; tail -n 40 "$LOGFILE" >&2; exit 1; fi
    ;;
  interactive|console)
    [[ -x "$PYTHON" ]] || { echo 'Missing .venv. Run ./install.sh first.' >&2; exit 1; }
    [[ -t 0 ]] || { echo 'Interactive terminal requires an SSH/TTY session.' >&2; exit 1; }
    load_env
    echo 'Starting GLORYX SSH control terminal (no HTTP listener).'
    exec "$PYTHON" "$ROOT/main.py" ;;
  help|-h|--help)
    usage
    ;;
  stop)
    if ! valid_pid; then rm -f "$PIDFILE"; echo 'GLORYX is not running (no managed process found).'; exit 0; fi
    pid=$(cat "$PIDFILE"); kill -TERM "$pid"
    for _ in {1..20}; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    if kill -0 "$pid" 2>/dev/null; then kill -KILL "$pid"; fi
    rm -f "$PIDFILE"; echo 'GLORYX stopped.'
    ;;
  restart)
    "$0" stop
    "$0" start
    ;;
  status)
    if valid_pid; then echo "GLORYX running (PID $(cat "$PIDFILE"))."; else rm -f "$PIDFILE"; echo 'GLORYX is not running.'; exit 1; fi
    ;;
  logs)
    [[ -f "$LOGFILE" ]] || { echo "No log file yet: $LOGFILE"; exit 0; }
    exec tail -n 100 -f "$LOGFILE"
    ;;
  reset-admin)
    if valid_pid; then echo 'Stop GLORYX before resetting credentials: ./gloryx.sh stop' >&2; exit 1; fi
    [[ -f "$ROOT/users.json" ]] || { echo 'No users.json exists yet; the admin user is provisioned on first login. Configure ADMIN_PASSWORD in .env.'; exit 0; }
    [[ -x "$PYTHON" ]] || { echo 'Missing .venv. Run ./install.sh first.' >&2; exit 1; }
    read -r -s -p 'New admin user password (12+ characters): ' first; echo
    read -r -s -p 'Confirm new password: ' second; echo
    [[ "$first" == "$second" && ${#first} -ge 12 ]] || { unset first second; echo 'Passwords must match and be at least 12 characters.' >&2; exit 1; }
    "$0" backup
    GLORYX_RESET_PASSWORD="$first" "$PYTHON" - "$ROOT/users.json" <<'PY'
import json, os, pathlib, shlex, sys, tempfile
import main
path = pathlib.Path(sys.argv[1])
with path.open(encoding='utf-8') as f:
    users = json.load(f)
if not isinstance(users, dict) or not isinstance(users.get('admin'), dict):
    raise SystemExit('Refusing reset: users.json has no valid admin record; data was not changed.')
new_password = os.environ.pop('GLORYX_RESET_PASSWORD')
users['admin']['password'] = main._hash_password(new_password)
fd, tmp = tempfile.mkstemp(prefix='.users-', dir=path.parent, text=True)
try:
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
except Exception:
    try: os.unlink(tmp)
    except OSError: pass
    raise
env_path = path.parent / '.env'
lines = env_path.read_text(encoding='utf-8').splitlines() if env_path.exists() else []
setting = 'ADMIN_PASSWORD=' + shlex.quote(new_password)
for i, line in enumerate(lines):
    if line.startswith('ADMIN_PASSWORD='):
        lines[i] = setting
        break
else:
    lines.append(setting)
env_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
os.chmod(env_path, 0o600)
print('Admin user password and protected .env setting reset. Other user records were preserved.')
PY
    unset first second
    echo 'Admin user and ADMIN_PASSWORD are updated. Restart GLORYX to apply the new environment setting.'
    ;;
  backup)
    stamp=$(date -u +%Y%m%dT%H%M%S%NZ)
    archive="$ROOT/backups/gloryx-$stamp.tar.gz"
    files=()
    for f in accounts.json token_cache.json devices.json glory.json clan_history.json clan_state.json users.json coupons.json notices.json .env; do [[ ! -f "$ROOT/$f" ]] || files+=("$f"); done
    [[ ${#files[@]} -gt 0 ]] || { echo 'No runtime files found to back up.'; exit 0; }
    tar -czf "$archive" "${files[@]}" teams
    chmod 600 "$archive"
    echo "Backup created: $archive (private; store a copy off-VPS securely)."
    ;;
  update)
    "$0" backup
    if [[ -n "$(git status --porcelain)" ]]; then echo 'Refusing update: working tree has changes. Review/stash them before updating.' >&2; exit 1; fi
    git pull --ff-only
    "$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt"
    echo 'Update complete. Restart with ./gloryx.sh restart'
    ;;
  *) usage; exit 2;;
esac
