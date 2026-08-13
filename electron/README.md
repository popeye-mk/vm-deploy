# VM Deploy — Electron shell (Linux + macOS)

A thin native-desktop wrapper. It launches the Python backend in `../` and
shows its web UI in an Electron window. All VM logic stays in Python; Electron
is only the shell + packaging.

## Dev run

```bash
# 1. make sure the Python backend is ready (from the parent folder):
cd .. && ./setup.sh && cd electron

# 2. install Electron and run:
npm install
npm start
```

The window opens once the backend is up on 127.0.0.1:5001.

## Build installers

```bash
npm install
npm run dist:linux    # -> dist/VM Deploy-*.AppImage
npm run dist:mac      # -> dist/VM Deploy-*.dmg   (run on a Mac)
npm run dist          # both (mac target only builds on macOS)
```

Windows is intentionally not a target.

## How it fits together

```
Electron window  ──loads──▶  http://127.0.0.1:5001   (Flask UI)
      │                              │
      └──spawns──▶ python app.py ────┘
                        │
                        ▼
            runner.py  ──local──▶ this machine's libvirt
                       ──ssh────▶ remote KVM host's libvirt
```

The controller (this app) runs on Linux or macOS. The KVM hosts it deploys to
must be Linux. Remote hosts are added in the UI ("+ Add host") as SSH targets.

## Packaging note (bundling Python)

For a fully self-contained installer that doesn't rely on the user's Python,
build the backend into a single binary with PyInstaller and point `main.js`
at it instead of `python3 app.py`. The current setup expects `.venv` or a
system `python3` on the machine — fine for your own laptops; swap to the
PyInstaller sidecar when you distribute more widely.
