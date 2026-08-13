# Roadmap

Rough priority order — contributions welcome.

- **Unattended Windows install** — generate an `autounattend.xml`, attach it as a
  second CD, install Win11 fully hands-off (cloud-init for Windows). Flagship idea.
- Password-login option in cloud-init (console access without SSH keys).
- TTL auto-teardown for throwaway fleets (`expires_after: 4h`).
- Live monitoring panel (CPU/RAM per VM, stuck-deploy detection).
- noVNC "Open console" button per VM.
- Auto-download cloud images from a URL with checksum verification.
- Fleet recipes (one-click presets) and "Clone this fleet".
- Template refresh job (patch base image, re-snapshot).
- Export a fleet to Terraform; git-backed fleet history.
- Email/webhook batch digest (module exists; set `VMDEPLOY_NOTIFY_EMAIL`).
