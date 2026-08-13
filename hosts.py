"""Registry of KVM hosts you can deploy to — local box + remote SSH targets.

Stored as JSON next to the app so it travels with you. A support engineer adds
each lab/customer host once, then picks it from a dropdown per deploy.
"""
import json
import os

from config import HOSTS_FILE

LOCAL_HOST = {"name": "local", "kind": "local",
              "images_dir": None}  # None -> use config.IMAGES_DIR


def _load():
    if not os.path.isfile(HOSTS_FILE):
        return []
    try:
        with open(HOSTS_FILE) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return []


def _save(hosts):
    os.makedirs(os.path.dirname(HOSTS_FILE) or ".", exist_ok=True)
    with open(HOSTS_FILE, "w") as f:
        json.dump(hosts, f, indent=2)


def list_hosts():
    """Always includes the built-in 'local' host first."""
    return [LOCAL_HOST, *_load()]


def get_host(name):
    for h in list_hosts():
        if h["name"] == name:
            return h
    return None


def add_host(name, target, ssh_opts=None, images_dir=None):
    """Register a remote SSH host. target = 'user@host' (optionally with :port
    handled via ssh_opts). Re-adding the same name updates it."""
    if name == "local":
        raise ValueError("'local' is reserved")
    hosts = [h for h in _load() if h["name"] != name]
    hosts.append({
        "name": name,
        "kind": "ssh",
        "target": target,
        "ssh_opts": ssh_opts or [],
        "images_dir": images_dir,  # None -> use config.IMAGES_DIR on that host
    })
    _save(hosts)
    return hosts


def remove_host(name):
    if name == "local":
        raise ValueError("cannot remove 'local'")
    _save([h for h in _load() if h["name"] != name])


def images_dir_for(host):
    from config import IMAGES_DIR
    return (host or {}).get("images_dir") or IMAGES_DIR
