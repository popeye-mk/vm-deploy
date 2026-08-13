#!/usr/bin/env bash
#
# Build the portable VM Deploy app end to end:
#   1. bundle the Python backend into a single standalone binary (PyInstaller)
#   2. package it inside an Electron desktop app (AppImage on Linux, dmg on macOS)
#
# Run this on the OS you want to build for:
#   ./build.sh           # auto-detects Linux/macOS
#
# Output: electron/dist/  (the .AppImage or .dmg you can copy to any machine)
#
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

say() { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; }

# --- 1. Python backend -> single binary ------------------------------------
say "Setting up Python venv + PyInstaller…"
python3 -m venv --system-site-packages .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt pyinstaller -q

say "Bundling backend into a standalone binary…"
pyinstaller --noconfirm --onefile --name vm-deploy-backend \
  --add-data "templates:templates" \
  --add-data "static:static" \
  --hidden-import yaml \
  app.py
deactivate
say "Backend binary: dist/vm-deploy-backend"

# --- 2. Electron app -------------------------------------------------------
if ! command -v npm >/dev/null 2>&1; then
  say "npm not found — install Node.js to build the Electron app."
  say "The standalone backend binary is ready in dist/ and can be run directly."
  exit 0
fi

say "Building the Electron desktop app…"
cd electron
npm install
case "$(uname -s)" in
  Darwin) npm run dist:mac ;;
  Linux)  npm run dist:linux ;;
  *)      say "Unknown OS — run 'npm run dist' manually." ;;
esac

say "Done. Look in electron/dist/ for your portable app."
