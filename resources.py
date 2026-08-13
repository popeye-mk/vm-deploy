"""Resource-aware scheduling + guardrails (spec sections 8, 16)."""
import shutil
import subprocess

from config import IMAGES_DIR, HOST_RAM_HEADROOM_MB, HOST_DISK_HEADROOM_GB


def host_free_ram_mb():
    """Free RAM in MB via /proc/meminfo (MemAvailable)."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def images_free_disk_gb():
    try:
        usage = shutil.disk_usage(IMAGES_DIR)
        return usage.free // (1024 ** 3)
    except OSError:
        return None


def running_allocation():
    """Sum vCPU + RAM allocated across defined libvirt domains.

    Best-effort; returns zeros if virsh is unavailable.
    """
    total_ram_mb, total_vcpu = 0, 0
    try:
        out = subprocess.run(["virsh", "list", "--all", "--name"],
                             capture_output=True, text=True, timeout=10)
        names = [n for n in out.stdout.split() if n.strip()]
        for name in names:
            info = subprocess.run(["virsh", "dominfo", name],
                                 capture_output=True, text=True, timeout=10).stdout
            for line in info.splitlines():
                if line.startswith("Max memory:"):
                    total_ram_mb += int(line.split()[2]) // 1024
                elif line.startswith("CPU(s):"):
                    total_vcpu += int(line.split()[1])
    except (subprocess.SubprocessError, OSError, ValueError):
        pass
    return {"ram_mb": total_ram_mb, "vcpus": total_vcpu}


def check_batch_fits(count, ram_mb_each, disk_gb_each, mode):
    """Return (ok, fits_count, message).

    fits_count = how many of the requested VMs actually fit given headroom.
    For clone mode, backing-file disks are near-zero at create time, so we only
    seriously weigh RAM there; ISO mode reserves full disk_gb per VM.
    """
    free_ram = host_free_ram_mb()
    free_disk = images_free_disk_gb()

    usable_ram = None if free_ram is None else max(0, free_ram - HOST_RAM_HEADROOM_MB)
    usable_disk = None if free_disk is None else max(0, free_disk - HOST_DISK_HEADROOM_GB)

    fits_by_ram = count if usable_ram is None or ram_mb_each <= 0 \
        else usable_ram // ram_mb_each
    if mode == "iso" and usable_disk is not None and disk_gb_each > 0:
        fits_by_disk = usable_disk // disk_gb_each
    else:
        fits_by_disk = count  # clone: thin-provisioned backing files

    fits_count = min(count, fits_by_ram, fits_by_disk)
    ok = fits_count >= count

    if ok:
        msg = (f"OK — {count} VM(s) fit "
               f"(free RAM {free_ram} MB, free disk {free_disk} GB).")
    else:
        msg = (f"Only {fits_count} of {count} requested VM(s) fit. "
               f"Free RAM {free_ram} MB (need {ram_mb_each} MB each, "
               f"keep {HOST_RAM_HEADROOM_MB} MB headroom); "
               f"free disk {free_disk} GB.")
    return ok, int(fits_count), msg
