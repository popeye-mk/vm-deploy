"""Core create/clone loop with optional parallelism, idempotency and safety.

Every host-side command goes through a `runner` (runner.py) so the exact same
engine deploys onto this machine or a remote KVM host over SSH.
"""
import posixpath
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import (DEFAULT_NETWORK, DEFAULT_OS_VARIANT,
                    DEFAULT_DISK_GB, MAX_VMS_PER_BATCH, DEPLOY_CONCURRENCY)
from cloud_init import generate_seed_iso
from resources import check_batch_fits
from state import record_vm, existing_names, delete_vm
from notify import notify_batch_complete
from runner import LocalRunner, make_runner
from hosts import get_host, images_dir_for


class DeployError(Exception):
    pass


def _live_domains(runner):
    """Names of all domains defined in libvirt on the host, or None if unknown."""
    try:
        out = runner.run(["virsh", "list", "--all", "--name"])
        return {n.strip() for n in out.splitlines() if n.strip()}
    except Exception:  # noqa: BLE001 — virsh missing/unreachable
        return None


def _firmware_args(params, mode="clone"):
    """virt-install args for firmware + TPM, matching virt-manager setups.

    UEFI modes force the Q35 chipset (Secure Boot needs SMM; i440FX lacks it).
    For ISO installs the boot order must explicitly put cdrom before hd —
    a custom --boot option otherwise overrides the order --cdrom implies,
    and the firmware drops to its menu instead of starting the installer.
    """
    extra = []
    fw = (params.get("firmware") or "bios").lower()
    order = "cdrom,hd," if mode == "iso" else ""

    # Secure Boot checkbox wins: it implies UEFI + Q35 regardless of dropdown.
    if params.get("secure_boot") or fw in ("uefi-secure", "secureboot"):
        extra += ["--machine", "q35",
                  "--boot",
                  order +
                  "firmware=efi,firmware.feature0.name=secure-boot,"
                  "firmware.feature0.enabled=yes,"
                  "firmware.feature1.name=enrolled-keys,"
                  "firmware.feature1.enabled=yes"]
    elif fw == "uefi":
        extra += ["--machine", "q35", "--boot", order + "firmware=efi"]
    if params.get("tpm"):
        extra += ["--tpm", "default"]
    return extra


def _source_format(runner, source_path):
    """Detect the template's real format (qcow2/raw) so the backing chain is
    correct — a wrong -F makes clones unbootable."""
    try:
        out = runner.run(["qemu-img", "info", source_path])
        for line in out.splitlines():
            if line.strip().startswith("file format:"):
                return line.split(":", 1)[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return "qcow2"


def _resolve_source(images_dir, filename):
    """Join a UI-supplied image path to the host's images dir.

    Subfolders are allowed ('Windows 11/win11.iso'); absolute paths and
    '..' traversal are not.
    """
    parts = filename.split("/")
    if (not filename or filename.startswith("/")
            or any(p in ("", ".", "..") for p in parts)):
        raise DeployError(f"Invalid source image name: {filename}")
    return posixpath.join(images_dir, filename)


def _create_one(name, mode, source_path, params, source_image, fleet,
                runner, vm_dir):
    """Create a single VM on the target host. Raises DeployError on failure.

    vm_dir: where the new disk + seed ISO are created (user-chosen, like the
    default machine folder in VirtualBox/Hyper-V).
    """
    disk_path = posixpath.join(vm_dir, f"{name}.qcow2")

    try:
        if mode == "clone":
            backing_fmt = _source_format(runner, source_path)
            runner.run(["qemu-img", "create", "-f", "qcow2",
                        "-b", source_path, "-F", backing_fmt, disk_path])

            seed_path = posixpath.join(vm_dir, f"{name}-seed.iso")
            generate_seed_iso(
                runner,
                hostname=name,
                username=params["username"],
                ssh_key=params["ssh_key"],
                output_path=seed_path,
                packages=params.get("packages"),
                runcmd=params.get("runcmd"),
            )
            runner.run(["virt-install",
                        "--name", name,
                        "--memory", str(params["ram_mb"]),
                        "--vcpus", str(params["vcpus"]),
                        "--disk", f"path={disk_path},format=qcow2",
                        "--disk", f"path={seed_path},device=cdrom",
                        "--network", f"network={params['network']}",
                        "--import",
                        "--os-variant", params["os_variant"],
                        *_firmware_args(params, "clone"),
                        "--noautoconsole"])

        elif mode == "iso":
            disk_gb = int(params.get("disk_gb") or DEFAULT_DISK_GB)
            runner.run(["qemu-img", "create", "-f", "qcow2", disk_path, f"{disk_gb}G"])
            # Attach the ISO as a PERMANENT cdrom (like virt-manager does), not
            # as --cdrom install-media: --cdrom ejects the ISO after the first
            # boot phase, which breaks installers that reboot mid-install
            # (Windows). Boot order stays cdrom-first so the installer starts.
            fw_args = _firmware_args(params, "iso")
            if "--boot" not in fw_args:
                fw_args += ["--boot", "cdrom,hd"]   # BIOS path needs it too
            runner.run(["virt-install",
                        "--name", name,
                        "--memory", str(params["ram_mb"]),
                        "--vcpus", str(params["vcpus"]),
                        "--disk", f"path={disk_path},format=qcow2",
                        "--disk", f"path={source_path},device=cdrom,readonly=on",
                        "--network", f"network={params['network']}",
                        "--os-variant", params["os_variant"],
                        *fw_args,
                        "--noautoconsole"])
        else:
            raise DeployError(f"Unknown mode: {mode}")
    except Exception as e:  # RunError -> DeployError, keep the loop uniform
        raise DeployError(str(e))

    record_vm(name, fleet, mode, source_image,
              tags=params.get("tags", ""),
              host=params.get("host", "local"))
    return name


def plan_batch(params):
    """Resolve names to create given idempotency + safety, without acting.

    Returns dict: names, skipped, mode, fits_ok, fits_count, fits_msg.
    """
    count = min(int(params["count"]), MAX_VMS_PER_BATCH)
    mode = params["mode"]
    prefix = params["prefix"]
    fleet = params.get("fleet") or prefix.rstrip("-")

    wanted = [f"{prefix}{i:02d}" for i in range(1, count + 1)]

    # Ask libvirt what actually exists on the target host — the DB alone can
    # be stale (VM deleted in virt-manager, or a failed undefine).
    host = get_host(params.get("host", "local")) or get_host("local")
    live = _live_domains(make_runner(host))
    db_names = existing_names()

    if live is None:                     # virsh unavailable — fall back to DB
        skipped = [n for n in wanted if n in db_names]
    else:
        skipped = [n for n in wanted if n in live]
        for n in wanted:                 # clean records for VMs gone from libvirt
            if n in db_names and n not in live:
                delete_vm(n)
    to_create = [n for n in wanted if n not in skipped]

    fits_ok, fits_count, fits_msg = check_batch_fits(
        len(to_create),
        int(params["ram_mb"]),
        int(params.get("disk_gb") or DEFAULT_DISK_GB),
        mode,
    )
    return {
        "fleet": fleet, "mode": mode,
        "names": to_create, "skipped": skipped,
        "fits_ok": fits_ok, "fits_count": fits_count, "fits_msg": fits_msg,
    }


def deploy_batch(params, status_cb=None, autoscale=True, post_deploy_fn=None):
    """Create a batch of VMs on the chosen host (local or remote SSH).

    params keys: mode, source_image, prefix, count, vcpus, ram_mb, disk_gb,
                 network, os_variant, username, ssh_key (clone),
                 packages, runcmd, tags, fleet, host (name from hosts.py)
    autoscale: if the batch won't fully fit, shrink to what fits instead of failing.
    post_deploy_fn: optional callable(list_of_names, fleet) run after creation.
    """
    def say(m):
        if status_cb:
            status_cb(m)

    params.setdefault("network", DEFAULT_NETWORK)
    params.setdefault("os_variant", DEFAULT_OS_VARIANT)

    plan = plan_batch(params)
    fleet, mode = plan["fleet"], plan["mode"]
    names = plan["names"]

    if plan["skipped"]:
        say(f"Skipping {len(plan['skipped'])} existing VM(s): "
            f"{', '.join(plan['skipped'])}")

    if not plan["fits_ok"]:
        if autoscale:
            names = names[:plan["fits_count"]]
            say(f"Resource check: {plan['fits_msg']} Auto-scaling to "
                f"{len(names)} VM(s).")
        else:
            raise DeployError(plan["fits_msg"])

    if not names:
        say("Nothing to create.")
        return {"created": [], "failed": []}

    host = get_host(params.get("host", "local")) or get_host("local")
    runner = make_runner(host)
    # Folder precedence: user's choice in the form > host default > app default.
    images_dir = params.get("images_dir") or images_dir_for(host)
    vm_dir = params.get("vm_dir") or images_dir
    say(f"Target host: {host['name']} ({runner.label})")
    say(f"Images from: {images_dir}   VM disks to: {vm_dir}")

    source_image = params["source_image"]
    source_path = _resolve_source(images_dir, source_image)
    try:
        runner.run(["mkdir", "-p", vm_dir])
    except Exception as e:  # noqa: BLE001
        raise DeployError(f"Cannot create VM folder {vm_dir}: {e}")

    created, failed = [], []
    workers = max(1, min(DEPLOY_CONCURRENCY, len(names)))
    say(f"Creating {len(names)} VM(s) with {workers} worker(s)...")

    if workers == 1:
        for i, name in enumerate(names, 1):
            say(f"Creating {name} ({i}/{len(names)})...")
            try:
                _create_one(name, mode, source_path, params, source_image, fleet,
                            runner, vm_dir)
                created.append(name)
                say(f"  ✓ {name} created")
            except DeployError as e:
                failed.append((name, str(e)))
                say(f"  ✗ {name} failed: {e}")
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_create_one, name, mode, source_path,
                                params, source_image, fleet, runner, vm_dir): name
                    for name in names}
            for fut in as_completed(futs):
                name = futs[fut]
                try:
                    fut.result()
                    created.append(name)
                    say(f"  ✓ {name} created")
                except DeployError as e:
                    failed.append((name, str(e)))
                    say(f"  ✗ {name} failed: {e}")

    ips = {}
    if created and post_deploy_fn:
        say("Running post-deploy (SSH wait, inventory, hosts)...")
        try:
            ips = post_deploy_fn(created, fleet) or {}
        except Exception as e:  # noqa: BLE001 - post-deploy must not crash batch
            say(f"Post-deploy warning: {e}")

    say(f"Done. Created {len(created)}, failed {len(failed)}.")
    notify_batch_complete(fleet, created, failed, ips)
    return {"created": created, "failed": failed, "ips": ips}
