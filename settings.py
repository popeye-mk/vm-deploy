"""User-adjustable settings, persisted in the data dir (~/.vmdeploy/settings.json).

Like VirtualBox/Hyper-V, the user picks where images come from and where VM
disks go — these are just defaults for the UI, editable at any time.
"""
import json
import os

from config import DATA_DIR, IMAGES_DIR

SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")


def load():
    s = {"images_dir": IMAGES_DIR, "vm_dir": ""}  # "" -> same as images_dir
    try:
        with open(SETTINGS_FILE) as f:
            s.update(json.load(f))
    except (OSError, json.JSONDecodeError):
        pass
    return s


def save(new):
    s = load()
    for k in ("images_dir", "vm_dir"):
        if k in new:
            s[k] = (new[k] or "").strip()
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)
    return s
