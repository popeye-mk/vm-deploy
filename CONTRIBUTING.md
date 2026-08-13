# Contributing

Thanks for your interest! This is a small, dependency-light project.

## Development setup

```bash
./setup.sh            # or: python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py         # http://127.0.0.1:5000
```

## Project layout

| File | Role |
|---|---|
| `app.py` | Flask routes + API |
| `deploy_engine.py` | core create/clone loop, firmware args |
| `runner.py` | run commands locally or over SSH |
| `hosts.py` | host registry (local + SSH targets) |
| `discovery.py` | scan image folders, guess OS variant |
| `cloud_init.py` | cloud-init seed ISO generation |
| `sshkeys.py` | in-app SSH key generation |
| `state.py` | SQLite state + audit log |
| `teardown.py` | destroy/undefine/remove |
| `resources.py` | free RAM/disk checks |
| `post_deploy.py` | SSH-wait, inventory, /etc/hosts, snapshots |
| `templates/`, `static/` | web UI |
| `electron/` | desktop shell (AppImage/dmg) |

## Guidelines

- Keep it dependency-light (stdlib + Flask + PyYAML).
- The engine must work through a `runner` so local and SSH stay identical.
- Test changes against a real libvirt host where possible.
- One feature per PR; describe what you tested.

## Reporting bugs

Open an issue with: the deploy log line, your firmware/mode choices, and
`virsh --version` / distro.
