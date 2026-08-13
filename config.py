"""Central configuration. Everything the app is allowed to touch is defined here."""
import os

# --- Writable data dir -----------------------------------------------------
# The app's own state (DB, host registry, saved fleets) must live somewhere
# writable and persistent — NOT inside the app bundle, which may be read-only
# or a temp dir when packaged (PyInstaller/AppImage). Defaults to ~/.vmdeploy.
DATA_DIR = os.environ.get("VMDEPLOY_DATA_DIR",
                          os.path.join(os.path.expanduser("~"), ".vmdeploy"))
try:
    os.makedirs(DATA_DIR, exist_ok=True)
except OSError:
    DATA_DIR = os.getcwd()

# --- Paths -----------------------------------------------------------------
# Restrict all file pickers to this one directory — no arbitrary paths from the UI.
# On a remote host this is interpreted on that host (see hosts.py images_dir).
# Default prefers a data-drive location over the root partition, to keep the
# OS install clean — first existing candidate wins, env var beats everything.
_IMAGES_CANDIDATES = ["/var/lib/libvirt/images"]
IMAGES_DIR = os.environ.get("VMDEPLOY_IMAGES_DIR") or next(
    (p for p in _IMAGES_CANDIDATES if os.path.isdir(p)), _IMAGES_CANDIDATES[-1])

# Where saved fleet YAML definitions live.
FLEETS_DIR = os.environ.get("VMDEPLOY_FLEETS_DIR",
                            os.path.join(DATA_DIR, "fleets"))

# Registry of KVM hosts (local + remote SSH targets) — travels with the app.
HOSTS_FILE = os.environ.get("VMDEPLOY_HOSTS_FILE",
                            os.path.join(DATA_DIR, "hosts.json"))

DB_PATH = os.environ.get("VMDEPLOY_DB",
                         os.path.join(DATA_DIR, "deployments.db"))

# --- Defaults --------------------------------------------------------------
DEFAULT_NETWORK = "default"
DEFAULT_OS_VARIANT = "generic"
DEFAULT_DISK_GB = 20

# --- Guardrails ------------------------------------------------------------
MAX_VMS_PER_BATCH = 20
# Keep this much host RAM (MB) free — never let a batch consume everything.
HOST_RAM_HEADROOM_MB = int(os.environ.get("VMDEPLOY_RAM_HEADROOM_MB", "1024"))
# Keep this much free disk (GB) in IMAGES_DIR after a batch.
HOST_DISK_HEADROOM_GB = int(os.environ.get("VMDEPLOY_DISK_HEADROOM_GB", "10"))
# Parallel VM creation workers (see spec section 7). 1 == sequential.
DEPLOY_CONCURRENCY = int(os.environ.get("VMDEPLOY_CONCURRENCY", "2"))

# --- Auth ------------------------------------------------------------------
# Single shared token gate. If unset, the app runs open (localhost only).
# Set VMDEPLOY_TOKEN to require an X-Auth-Token header / ?token= query param.
AUTH_TOKEN = os.environ.get("VMDEPLOY_TOKEN", "")
BIND_HOST = os.environ.get("VMDEPLOY_HOST", "127.0.0.1")
BIND_PORT = int(os.environ.get("VMDEPLOY_PORT", "5000"))

# --- Notifications ---------------------------------------------------------
# Reuse the msmtp channel already wired on the OptiPlex (spec section 4).
NOTIFY_EMAIL = os.environ.get("VMDEPLOY_NOTIFY_EMAIL", "")   # "" disables email
NOTIFY_WEBHOOK = os.environ.get("VMDEPLOY_NOTIFY_WEBHOOK", "")  # Slack/Discord URL

# --- OS variant guessing ---------------------------------------------------
# crude filename -> os-variant guesser, extend as needed
OS_VARIANT_HINTS = {
    "ubuntu24": "ubuntu24.04",
    "ubuntu22": "ubuntu22.04",
    "ubuntu20": "ubuntu20.04",
    "debian12": "debian12",
    "debian11": "debian11",
    "fedora": "fedora-unknown",
    "rocky9": "rocky9",
    "alma9": "almalinux9",
    "windows10": "win10",
    "windows11": "win11",
    "win10": "win10",
    "win11": "win11",
    "zorin": "ubuntu22.04",   # Zorin 17 is Ubuntu 22.04 based
}
