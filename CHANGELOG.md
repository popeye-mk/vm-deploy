# Changelog

## 0.1.0 — first public release

- Batch deploy VMs from a web UI: ISO install or cloud-init template clone.
- Firmware options: BIOS, UEFI, Secure Boot, TPM 2.0 (Secure Boot auto UEFI+Q35).
- Verified: Windows 11 install (Secure Boot + TPM) and Linux clones on real hardware.
- Local + remote (SSH) hosts via a shared runner; host-aware teardown.
- User-chosen image and VM folders (with subfolder scanning), remembered.
- In-app SSH key generator.
- Fleet dashboard with search and confirmed teardown.
- SQLite state, idempotent re-runs, resource-aware auto-scaling, audit log.
- Post-deploy: SSH-wait, Ansible inventory, /etc/hosts, snapshots.
- CLI + YAML fleet definitions.
- Packaging: standalone PyInstaller binary + Electron desktop app.
