#!/usr/bin/env bash
#
# One-shot setup for VM Deploy on a Debian/Ubuntu/Zorin KVM host (the OptiPlex).
# Installs host packages, enables libvirt, sets up the images dir, adds you to
# the right groups, and installs the Python deps into a local virtualenv.
#
# Safe to re-run — every step checks before acting.
#
#   chmod +x setup.sh
#   ./setup.sh
#
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGES_DIR="${VMDEPLOY_IMAGES_DIR:-/var/lib/libvirt/images}"
VENV_DIR="$APP_DIR/.venv"

say()  { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*"; }

if [[ $EUID -eq 0 ]]; then
    warn "Run this as your normal user (it will call sudo when needed), not as root."
    exit 1
fi

if ! command -v apt-get >/dev/null 2>&1; then
    warn "This script targets apt-based systems (Debian/Ubuntu/Zorin). Install the"
    warn "equivalents of: libvirt, virtinst, qemu-utils, cloud-image-utils manually."
    exit 1
fi

# ---------------------------------------------------------------------------
say "Installing host packages (libvirt, virt-install, qemu, cloud-init tools)…"
sudo apt-get update -qq
sudo apt-get install -y \
    libvirt-clients libvirt-daemon-system virtinst \
    qemu-utils cloud-image-utils \
    ovmf swtpm swtpm-tools \
    python3 python3-venv python3-pip \
    python3-gi python3-gi-cairo gir1.2-webkit2-4.1   # pywebview desktop backend
# ovmf = UEFI/Secure Boot firmware for VMs; swtpm = TPM 2.0 emulator

# ---------------------------------------------------------------------------
say "Enabling the libvirt daemon…"
sudo systemctl enable --now libvirtd

say "Ensuring the default virtual network is up and set to autostart…"
if ! sudo virsh net-info default >/dev/null 2>&1; then
    warn "No 'default' network found — creating the standard NAT network."
    sudo virsh net-define /usr/share/libvirt/networks/default.xml 2>/dev/null || true
fi
sudo virsh net-autostart default 2>/dev/null || true
sudo virsh net-start default 2>/dev/null || true

# ---------------------------------------------------------------------------
say "Adding $USER to the libvirt and kvm groups…"
sudo usermod -aG libvirt,kvm "$USER" || true

# ---------------------------------------------------------------------------
say "Preparing the images directory: $IMAGES_DIR"
sudo mkdir -p "$IMAGES_DIR"
if [[ "$IMAGES_DIR" == /var/lib/libvirt/* ]]; then
    # Let libvirt manage ownership; just make sure it exists and is readable.
    sudo chmod 0771 "$IMAGES_DIR" || true
else
    # Data-drive dir: owned by you so no sudo needed to drop images in;
    # world-readable so qemu (libvirt-qemu user) can read backing files.
    sudo chown "$USER" "$IMAGES_DIR"
    sudo chmod 0755 "$IMAGES_DIR"
fi

# ---------------------------------------------------------------------------
say "Setting up the Python virtualenv…"
# --system-site-packages: lets the venv see apt-installed GTK bindings
# (python3-gi), which pywebview needs for the desktop window.
python3 -m venv --system-site-packages "$VENV_DIR"
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q
pip install -r "$APP_DIR/requirements.txt" -q
deactivate

# ---------------------------------------------------------------------------
say "Setup complete."
cat <<EOF

Next steps:
  1. Drop a base image into:  $IMAGES_DIR
       - a .qcow2 cloud image  -> fast "clone" mode (recommended)
       - a .iso installer      -> full "ISO install" mode
     (You may need sudo to copy into that folder.)

  2. IMPORTANT: log out and back in once, so the new 'libvirt'/'kvm' group
     membership takes effect. Check with:  groups | grep libvirt

  3. Launch the app:
       ./run.sh            # native desktop window (on this machine)
       ./run.sh --web      # browser at http://127.0.0.1:5000 (reach from LAN)

EOF
