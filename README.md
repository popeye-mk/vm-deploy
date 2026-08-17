# VM Deploy

Batch-deploy KVM/libvirt virtual machines from a simple web UI — on the machine
you're at, or on any remote Linux/KVM host over SSH. Built for support engineers
and homelab use: pick an image, set a count, click deploy.

Runs on Linux and macOS as the controller; the KVM hosts it deploys to are Linux.

## Features

- **Two modes** — full ISO install, or fast cloud-init template clone (VM ready in ~1 min).
- **Batch deploys** — spin up N VMs at once with a naming prefix (`lab-01`, `lab-02`, ...).
- **Firmware options** — BIOS, UEFI, Secure Boot, and TPM 2.0 as simple checkboxes
  (Secure Boot auto-switches the VM to UEFI + Q35). Deploy Windows 11 VMs that pass
  the hardware checks.
- **Local or remote** — add SSH hosts and deploy onto them; the same engine runs
  commands locally or over SSH.
- **Pick your folders** — choose where images live and where VM disks are created,
  like VirtualBox/Hyper-V. Scans subfolders.
- **SSH key generator** — generate a keypair from the UI for cloud-init clones.
- **Fleet dashboard** — VMs grouped by fleet, search, one-click teardown (typed confirm).
- **State & safety** — SQLite tracking, idempotent re-runs, resource checks that
  auto-scale a batch to fit free RAM/disk, audit log.
- **Post-deploy** — wait for IP/SSH, generate an Ansible inventory, update `/etc/hosts`,
  snapshot first boot.
- **CLI + YAML** — `python cli.py fleets/my-fleet.yaml` for scripted/repeatable deploys.
- **Portable** — bundle into a single binary and an Electron desktop app (AppImage/dmg).

## Quick start

```bash
# On a Linux KVM host:
./setup.sh          # installs libvirt/qemu/cloud tools + a Python venv
# log out/in once (libvirt group), then:
./run.sh --web      # http://127.0.0.1:5000
```

Put images in `/var/lib/libvirt/images` (or point the "Image folder" field
anywhere), then deploy.

## Requirements

- A Linux host with KVM/libvirt for running VMs.
- Host packages (installed by `setup.sh`): libvirt-clients, libvirt-daemon-system,
  virtinst, qemu-utils, cloud-image-utils, ovmf, swtpm.
- Python 3.10+ and Flask (in the venv).

## Build the desktop app

```bash
sudo apt install nodejs npm
./build.sh          # -> electron/dist/*.AppImage  (or *.dmg on macOS)
```

## Configuration (all optional, via environment variables)

| Variable | Purpose |
|---|---|
| `VMDEPLOY_IMAGES_DIR` | default image directory |
| `VMDEPLOY_DATA_DIR` | where app state lives (default `~/.vmdeploy`) |
| `VMDEPLOY_TOKEN` | require a shared token on the UI/API |
| `VMDEPLOY_HOST` / `VMDEPLOY_PORT` | bind address (default `127.0.0.1:5000`) |
| `VMDEPLOY_CONCURRENCY` | parallel VM creates |
| `VMDEPLOY_NOTIFY_EMAIL` / `VMDEPLOY_NOTIFY_WEBHOOK` | batch digest notifications |

## Security note

The app can create and delete VMs. It binds to `127.0.0.1` by default. If you
expose it on a LAN, set `VMDEPLOY_TOKEN` and put it behind your own auth/proxy.

## Documentation

- [User manual](docs/MANUAL.md) — step-by-step usage
- [Roadmap](docs/ROADMAP.md) — planned features
- [Contributing](CONTRIBUTING.md) — dev setup and guidelines
- [Changelog](CHANGELOG.md)

## License

GNU AGPL-3.0 — see [LICENSE](LICENSE).
