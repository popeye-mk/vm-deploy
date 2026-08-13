"""Scan the images directory and guess OS variants from filenames."""
import os
import re

from config import IMAGES_DIR, OS_VARIANT_HINTS, DEFAULT_OS_VARIANT


def list_images():
    """Return (isos, templates) found in IMAGES_DIR."""
    isos, templates = [], []
    if not os.path.isdir(IMAGES_DIR):
        return isos, templates
    for f in sorted(os.listdir(IMAGES_DIR)):
        full = os.path.join(IMAGES_DIR, f)
        if not os.path.isfile(full):
            continue
        low = f.lower()
        if low.endswith(".iso"):
            isos.append(f)
        elif low.endswith((".qcow2", ".img")):
            templates.append(f)
    return isos, templates


def list_images_on(runner, images_dir):
    """List (isos, templates) in images_dir on the target host via a runner.

    Scans SUBFOLDERS too (up to 3 levels) — people organize ISOs in folders
    like 'Windows 11/', 'linux_os/'. Entries are shown as relative paths,
    e.g. 'Windows 11/Win11_25H2.iso'. Works local or over SSH.
    """
    isos, templates = [], []
    try:
        out = runner.run(["find", images_dir, "-maxdepth", "3", "-type", "f",
                          "(", "-iname", "*.iso", "-o", "-iname", "*.qcow2",
                          "-o", "-iname", "*.img", ")"])
    except Exception:
        return isos, templates
    base = images_dir.rstrip("/") + "/"
    for p in sorted(x.strip() for x in out.splitlines() if x.strip()):
        rel = p[len(base):] if p.startswith(base) else p
        low = rel.lower()
        if low.endswith(".iso"):
            isos.append(rel)
        else:
            templates.append(rel)
    return isos, templates


def guess_os_variant(filename):
    name = filename.lower()
    for hint, variant in OS_VARIANT_HINTS.items():
        if hint in name:
            return variant
    # try osinfo-detect style version match, e.g. ubuntu-24.04 -> ubuntu24.04
    m = re.search(r"(ubuntu|debian|fedora|rocky|alma)[-_]?(\d+)\.?(\d+)?", name)
    if m:
        distro, major, minor = m.group(1), m.group(2), m.group(3) or ""
        return f"{distro}{major}.{minor}" if minor else f"{distro}{major}"
    return DEFAULT_OS_VARIANT


def safe_source_path(filename):
    """Resolve a UI-supplied filename to a path *inside* IMAGES_DIR only.

    Prevents path-traversal (e.g. '../../etc/passwd') from the form/API.
    """
    base = os.path.realpath(IMAGES_DIR)
    candidate = os.path.realpath(os.path.join(base, filename))
    if not candidate.startswith(base + os.sep):
        raise ValueError(f"Refusing path outside images dir: {filename}")
    if not os.path.isfile(candidate):
        raise ValueError(f"Source image not found: {filename}")
    return candidate
