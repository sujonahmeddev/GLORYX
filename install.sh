#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
fail(){ printf 'ERROR: %s\n' "$*" >&2; exit 1; }
ok(){ printf '\033[1;32m[OK]\033[0m %s\n' "$*"; }

[[ -f main.py && -f requirements.txt ]] || fail 'Run this script from the GLORYX repository.'
command -v python3 >/dev/null 2>&1 || fail 'Python 3 was not found. Install Python 3.10 or newer first.'
python3 - <<'PY' || exit 1
import sys
if sys.version_info < (3, 10):
    print('ERROR: GLORYX needs Python 3.10 or newer; found ' + sys.version.split()[0], file=sys.stderr)
    raise SystemExit(1)
print('Python ' + sys.version.split()[0] + ' detected')
PY

install_system_prerequisites(){
  if command -v apt-get >/dev/null 2>&1; then
    if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
      apt-get update && apt-get install -y python3-venv python3-dev build-essential libffi-dev libssl-dev
    elif command -v sudo >/dev/null 2>&1; then
      sudo apt-get update && sudo apt-get install -y python3-venv python3-dev build-essential libffi-dev libssl-dev
    else
      fail 'System packages are missing. Ask an administrator to install python3-venv, python3-dev, build-essential, libffi-dev, and libssl-dev.'
    fi
  else
    fail 'Python build/venv prerequisites are missing. Install the equivalent packages for your Linux distribution.'
  fi
}

if ! python3 -c 'import venv' >/dev/null 2>&1; then install_system_prerequisites; fi

if [[ ! -x .venv/bin/python ]]; then
  if ! python3 -m venv .venv; then
    install_system_prerequisites
    python3 -m venv .venv
  fi
  ok 'Created .venv'
else
  ok 'Using existing .venv (not overwritten)'
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
mkdir -p teams assets templates backups logs
[[ -f .env ]] || { cp .env.example .env; chmod 600 .env; printf 'Created .env from example. Edit ADMIN_PASSWORD before public use.\n'; }
chmod 600 .env 2>/dev/null || true
ok 'Dependencies installed. Runtime data was not changed.'
printf '\nNext: edit %s/.env, then open the SSH control terminal with:\n  cd %q && ./gloryx.sh interactive\n' "$ROOT" "$ROOT"
printf 'For saved-account background autoload, use: ./gloryx.sh start\n'
