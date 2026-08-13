#!/usr/bin/env bash
#
# Launch VM Deploy. Uses the local virtualenv created by setup.sh.
#
#   ./run.sh            # native desktop window (default)
#   ./run.sh --web      # browser mode: http://127.0.0.1:5000
#
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$APP_DIR/.venv"

if [[ ! -d "$VENV_DIR" ]]; then
    echo "No virtualenv found. Run ./setup.sh first." >&2
    exit 1
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
cd "$APP_DIR"

# UEFI/Secure Boot + TPM support check — install quietly if missing.
missing=()
[[ -e /usr/share/OVMF ]] || missing+=(ovmf)
command -v swtpm >/dev/null 2>&1 || missing+=(swtpm swtpm-tools)
if (( ${#missing[@]} )); then
    echo "Installing VM firmware/TPM support: ${missing[*]} (needs sudo)…"
    sudo apt-get install -y "${missing[@]}" || \
        echo "WARNING: could not install ${missing[*]} — UEFI/TPM VMs may fail."
fi

if [[ "${1:-}" == "--web" ]]; then
    URL="http://${VMDEPLOY_HOST:-127.0.0.1}:${VMDEPLOY_PORT:-5000}"
    echo "Starting web mode on $URL"
    # pop the browser once the server is up
    ( sleep 2; xdg-open "$URL" >/dev/null 2>&1 || true ) &
    exec python app.py
else
    echo "Opening desktop window… (use ./run.sh --web for browser mode)"
    exec python desktop.py
fi
