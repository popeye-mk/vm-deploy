"""Post-deploy automation: SSH-wait, inventory, /etc/hosts, snapshots (section 3)."""
import os
import socket
import subprocess
import time

from state import update_vm


def get_vm_ip(name, timeout=180, interval=5):
    """Poll `virsh domifaddr` until the VM reports a lease IP, or timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            out = subprocess.run(
                ["virsh", "domifaddr", name, "--source", "lease"],
                capture_output=True, text=True, timeout=10).stdout
            for line in out.splitlines():
                parts = line.split()
                for p in parts:
                    if "/" in p and p.count(".") == 3:
                        return p.split("/")[0]
        except (subprocess.SubprocessError, OSError):
            pass
        time.sleep(interval)
    return None


def wait_for_ssh(ip, port=22, timeout=180, interval=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((ip, port), timeout=5):
                return True
        except OSError:
            time.sleep(interval)
    return False


def write_ansible_inventory(fleet, name_to_ip, out_dir="/tmp"):
    """Generate an Ansible inventory grouping the fleet's VMs."""
    path = os.path.join(out_dir, f"{fleet}-inventory.ini")
    with open(path, "w") as f:
        f.write(f"[{fleet}]\n")
        for name, ip in name_to_ip.items():
            if ip:
                f.write(f"{name} ansible_host={ip}\n")
    return path


def update_etc_hosts(name_to_ip, marker="# vm-deploy"):
    """Append/refresh hostname->IP entries in /etc/hosts (best-effort, needs sudo)."""
    try:
        with open("/etc/hosts") as f:
            lines = [l for l in f if marker not in l]
        for name, ip in name_to_ip.items():
            if ip:
                lines.append(f"{ip}\t{name} {marker}\n")
        # Write via sudo tee so it works when the app lacks direct write perms.
        content = "".join(lines)
        subprocess.run(["sudo", "tee", "/etc/hosts"], input=content,
                       text=True, capture_output=True, check=False)
        return True
    except OSError:
        return False


def snapshot(name, label="clean-first-boot"):
    """Take a rollback snapshot right after first successful boot."""
    try:
        subprocess.run(
            ["virsh", "snapshot-create-as", name, label,
             "First clean boot via vm-deploy"],
            capture_output=True, text=True, timeout=60, check=False)
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def run_post_deploy(names, fleet, do_snapshot=True, do_hosts=True,
                    do_inventory=True, ssh_timeout=180):
    """Orchestrate the whole post-deploy flow. Returns {name: ip}."""
    name_to_ip = {}
    for name in names:
        ip = get_vm_ip(name, timeout=ssh_timeout)
        name_to_ip[name] = ip
        if ip:
            update_vm(name, ip=ip, status="running")
            wait_for_ssh(ip, timeout=ssh_timeout)
            if do_snapshot:
                snapshot(name)
        else:
            update_vm(name, status="no-ip")

    if do_inventory:
        write_ansible_inventory(fleet, name_to_ip)
    if do_hosts:
        update_etc_hosts(name_to_ip)
    return name_to_ip
