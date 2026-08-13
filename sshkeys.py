"""App-managed SSH keypair — generated from the UI.

Where the key lives:
- If the user picked a VM folder, the key is created THERE, next to the VM
  disks — everything for the job in one place.
- Otherwise it defaults to the app data dir on disk (~/.vmdeploy/keys/).

Connect to deployed VMs with:
    ssh -i <key_path> <user>@<ip>
"""
import os
import subprocess

from config import DATA_DIR

DEFAULT_KEYS_DIR = os.path.join(DATA_DIR, "keys")
KEY_NAME = "vmdeploy_ed25519"


def _paths(folder=None):
    base = (folder or "").strip() or DEFAULT_KEYS_DIR
    key = os.path.join(base, KEY_NAME)
    return key, key + ".pub"


def get_public_key(folder=None):
    _, pub = _paths(folder)
    try:
        with open(pub) as f:
            return f.read().strip()
    except OSError:
        return ""


def generate(folder=None, comment="vmdeploy"):
    """Create the keypair (if missing) in the chosen folder; return info."""
    key, pub = _paths(folder)
    os.makedirs(os.path.dirname(key), exist_ok=True)
    if not os.path.isfile(key):
        subprocess.run(
            ["ssh-keygen", "-t", "ed25519", "-N", "", "-C", comment, "-f", key],
            check=True, capture_output=True, text=True,
        )
        os.chmod(key, 0o600)
    return key_info(folder)


def key_info(folder=None):
    key, _ = _paths(folder)
    return {
        "public_key": get_public_key(folder),
        "private_key_path": key,
        "exists": os.path.isfile(key),
        "ssh_hint": f"ssh -i {key} <user>@<ip>",
    }
