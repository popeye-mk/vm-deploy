"""Generate per-VM cloud-init NoCloud seed ISOs (local or remote via a runner)."""
import posixpath

USER_DATA_TEMPLATE = """#cloud-config
hostname: {hostname}
manage_etc_hosts: true
users:
  - name: {username}
    ssh_authorized_keys:
      - {ssh_key}
    sudo: ALL=(ALL) NOPASSWD:ALL
    groups: sudo
    shell: /bin/bash
ssh_pwauth: false
{packages_block}{runcmd_block}"""

META_DATA_TEMPLATE = """instance-id: {hostname}
local-hostname: {hostname}
"""


def _yaml_list_block(key, items):
    if not items:
        return ""
    lines = "\n".join(f"  - {i}" for i in items)
    return f"{key}:\n{lines}\n"


def generate_seed_iso(runner, hostname, username, ssh_key, output_path,
                      packages=None, runcmd=None, workdir=None):
    """Build a NoCloud seed ISO for cloud-init using cloud-localds.

    Runs *on the target host* via the runner (local or SSH), so the seed ISO
    lands next to the VM disk whether the host is this machine or remote.

    packages / runcmd are optional lists layered in per-fleet (spec section 2).
    """
    packages_block = _yaml_list_block("packages", packages)
    runcmd_block = _yaml_list_block("runcmd", runcmd)

    user_data = USER_DATA_TEMPLATE.format(
        hostname=hostname,
        username=username,
        ssh_key=ssh_key,
        packages_block=packages_block,
        runcmd_block=runcmd_block,
    )
    meta_data = META_DATA_TEMPLATE.format(hostname=hostname)

    # Work in the target dir alongside the output (posix paths — target is Linux).
    base = workdir or posixpath.dirname(output_path) or "/tmp"
    ud_path = posixpath.join(base, f".{hostname}-user-data")
    md_path = posixpath.join(base, f".{hostname}-meta-data")

    runner.write_file(ud_path, user_data)
    runner.write_file(md_path, meta_data)
    runner.run(["cloud-localds", output_path, ud_path, md_path])
    # Best-effort cleanup of the scratch files.
    runner.run(["rm", "-f", ud_path, md_path])
    return output_path
