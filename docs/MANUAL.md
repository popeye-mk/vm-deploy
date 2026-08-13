# VM Deploy — User Manual

Simple steps for daily use.

## Start the app

```bash
./run.sh --web        # server + browser at http://127.0.0.1:5000
```

(First time on a machine: run `./setup.sh` once, log out/in, then `./run.sh`.)

## Create a VM from an ISO

1. **Mode**: `Full ISO install`
2. **Image folder**: the folder holding your ISOs -> **Rescan** -> pick it
3. **VM folder**: where the disk is created (e.g. `/var/lib/libvirt/images`)
4. Set disk size, vCPUs, RAM
5. For Windows 11: tick **Secure Boot** and **TPM 2.0**
6. **Deploy**, then open the VM console in virt-manager and press a key at
   "Press any key to boot from CD"

## Create a VM fast (template clone)

1. **Mode**: `Template clone`. Point Image folder at a cloud qcow2 image.
2. Click **Generate key** (or paste your SSH public key).
3. Count / vCPUs / RAM -> **Deploy**. Ready to SSH in ~1 min.

Connect: `ssh -i <key-path> <user>@<ip>` (the app shows the exact command).

## Remote hosts

**+ Add host** -> name + `user@ip` -> **Test** -> select as Target host, deploy.
The remote box needs Linux + libvirt/qemu and your SSH key authorized.

## Fleet dashboard

Groups VMs by fleet, with search and one-click **Delete fleet** (type the name
to confirm).

## Firmware must match the image

- Full ISO install -> any firmware you choose (fresh install partitions the disk).
- Template clone -> firmware must match how that template was installed
  (a BIOS image only boots as BIOS; a UEFI/Secure Boot image needs UEFI).

## If something is wrong

| Problem | Fix |
|---|---|
| Dropdown empty | check Image folder path, click Rescan |
| "GTK cannot be loaded" | use `./run.sh --web` |
| Deploy fails instantly | read the red line in the log |
| VM drops to firmware menu | Boot Manager -> pick the DVD/CD entry |
