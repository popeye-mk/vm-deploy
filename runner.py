"""Command runner — execute shell commands and write files either locally or on
a remote KVM host over SSH.

This is the portability layer. The deploy engine builds command lists and file
contents; the runner decides *where* they execute:

    LocalRunner()                      -> runs on this machine (you're on the host)
    SSHRunner("user@host")             -> runs on a remote Linux/KVM host via ssh

The remote host needs the usual libvirt tools (virsh, virt-install, qemu-img,
cloud-localds); the controlling machine (your laptop) only needs an ssh client.
"""
import shlex
import subprocess


class RunError(Exception):
    pass


class LocalRunner:
    kind = "local"
    label = "local"

    def run(self, cmd, input_text=None, timeout=None):
        result = subprocess.run(cmd, capture_output=True, text=True,
                                input=input_text, timeout=timeout)
        if result.returncode != 0:
            raise RunError(f"Command failed: {' '.join(cmd)}\n{result.stderr.strip()}")
        return result.stdout

    def write_file(self, remote_path, content):
        with open(remote_path, "w") as f:
            f.write(content)

    def exists(self, path):
        import os
        return os.path.exists(path)


class SSHRunner:
    """Run commands + push files on a remote host over SSH.

    target: "user@host" or just "host". extra_opts: list of ssh flags
            (e.g. ["-i", "/path/key", "-p", "2222"]).
    """
    kind = "ssh"

    def __init__(self, target, extra_opts=None):
        self.target = target
        self.label = target
        self.extra_opts = extra_opts or []
        # Batch mode so a bad/unknown host fails fast instead of prompting.
        self._base = ["ssh", "-o", "BatchMode=yes",
                      "-o", "StrictHostKeyChecking=accept-new", *self.extra_opts,
                      target]

    def _ssh(self, remote_cmd_str):
        return [*self._base, remote_cmd_str]

    def run(self, cmd, input_text=None, timeout=None):
        remote = " ".join(shlex.quote(c) for c in cmd)
        full = self._ssh(remote)
        result = subprocess.run(full, capture_output=True, text=True,
                                input=input_text, timeout=timeout)
        if result.returncode != 0:
            raise RunError(f"SSH command failed on {self.target}: {remote}\n"
                           f"{result.stderr.strip()}")
        return result.stdout

    def write_file(self, remote_path, content):
        # Stream the content over ssh into the target path via cat.
        remote = f"cat > {shlex.quote(remote_path)}"
        full = self._ssh(remote)
        result = subprocess.run(full, input=content, text=True,
                                capture_output=True)
        if result.returncode != 0:
            raise RunError(f"Failed writing {remote_path} on {self.target}: "
                           f"{result.stderr.strip()}")

    def exists(self, path):
        try:
            self.run(["test", "-e", path])
            return True
        except RunError:
            return False


def make_runner(host):
    """Build a runner from a host dict (see hosts.py).

    host = {"name":..., "kind":"local"} or
           {"name":..., "kind":"ssh", "target":"user@host", "ssh_opts":[...]}
    """
    if not host or host.get("kind", "local") == "local":
        return LocalRunner()
    return SSHRunner(host["target"], host.get("ssh_opts"))


def connect_uri(host):
    """libvirt connection URI for a host — used with `virsh -c` when needed.

    We mostly run tools *on* the host via the runner, so the local default is
    fine; the remote URI is handy for read-only queries from the controller.
    """
    if not host or host.get("kind", "local") == "local":
        return "qemu:///system"
    return f"qemu+ssh://{host['target']}/system"
