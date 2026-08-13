"""Teardown automation: destroy + undefine + remove disks (spec section 6).

Host-aware: each VM records which host it was created on, and teardown runs
virsh/rm on that same host through a runner (local or SSH).
"""
import posixpath

from state import list_vms, delete_vm, get_vm
from hosts import get_host, images_dir_for
from runner import make_runner


def _virsh(runner, args):
    try:
        runner.run(["virsh", *args])
        return True
    except Exception:  # noqa: BLE001 — teardown is best-effort per step
        return False


def destroy_vm(name, remove_disk=True):
    """Stop, undefine, and optionally delete the disk + seed for one VM,
    on whichever host it was deployed to."""
    vm = get_vm(name) or {}
    host = get_host(vm.get("host", "local")) or get_host("local")
    runner = make_runner(host)
    images_dir = images_dir_for(host)

    steps = [f"host: {host['name']}"]
    if _virsh(runner, ["destroy", name]):          # power off (ok if already off)
        steps.append("destroyed")
    # --nvram is required for UEFI/Secure Boot VMs, otherwise undefine fails
    # silently and the name stays taken in libvirt.
    if not _virsh(runner, ["undefine", name, "--remove-all-storage",
                           "--snapshots-metadata", "--nvram"]):
        # fall back for older libvirt / BIOS domains
        if not _virsh(runner, ["undefine", name, "--remove-all-storage",
                               "--snapshots-metadata"]):
            _virsh(runner, ["undefine", name, "--snapshots-metadata"])
    steps.append("undefined")

    if remove_disk:
        for suffix in (".qcow2", "-seed.iso"):
            p = posixpath.join(images_dir, f"{name}{suffix}")
            try:
                runner.run(["rm", "-f", p])
                steps.append(f"removed {posixpath.basename(p)}")
            except Exception:  # noqa: BLE001
                pass

    delete_vm(name)
    return steps


def destroy_fleet(fleet, remove_disk=True):
    """Tear down every VM recorded under a fleet. Returns per-VM results."""
    results = {}
    for vm in list_vms(fleet):
        results[vm["name"]] = destroy_vm(vm["name"], remove_disk=remove_disk)
    return results


def fleet_exists(fleet):
    return bool(list_vms(fleet))
