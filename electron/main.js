// Electron shell for VM Deploy (Linux + macOS).
//
// It does NOT reimplement the app — it launches the existing Python backend
// (the Flask controller in ../) and loads its web UI in a native window.
// The Python side handles all libvirt/SSH work, so nothing is duplicated.

const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const net = require("net");

const fs = require("fs");
const APP_ROOT = path.join(__dirname, "..");        // vm-deploy-app/
const PORT = process.env.VMDEPLOY_PORT || "5001";
let py = null;
let win = null;

// Locate the backend, most-portable first:
//   1. bundled standalone binary inside the packaged app (no Python needed)
//   2. a freshly built binary in ../dist (dev, after build.sh)
//   3. the .venv python running app.py (dev)
//   4. system python3 running app.py (last resort)
function backendCommand() {
  const binName = "vm-deploy-backend";
  const candidates = [
    path.join(process.resourcesPath || "", "backend", binName),
    path.join(APP_ROOT, "dist", binName),
  ];
  for (const c of candidates) {
    try { fs.accessSync(c, fs.constants.X_OK); return { cmd: c, args: [] }; }
    catch (_) { /* keep looking */ }
  }
  const venvPy = path.join(APP_ROOT, ".venv", "bin", "python");
  const py = fs.existsSync(venvPy) ? venvPy : "python3";
  return { cmd: py, args: [path.join(APP_ROOT, "app.py")] };
}

function startBackend() {
  const { cmd, args } = backendCommand();
  console.log("backend:", cmd, args.join(" "));
  py = spawn(cmd, args, {
    cwd: APP_ROOT,
    env: { ...process.env, VMDEPLOY_HOST: "127.0.0.1", VMDEPLOY_PORT: PORT },
  });
  py.stdout.on("data", d => process.stdout.write(`[backend] ${d}`));
  py.stderr.on("data", d => process.stderr.write(`[backend] ${d}`));
  py.on("exit", code => { if (code) console.error("backend exited", code); });
}

function waitForPort(port, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    (function probe() {
      const s = net.connect(port, "127.0.0.1");
      s.on("connect", () => { s.end(); resolve(); });
      s.on("error", () => {
        s.destroy();
        if (Date.now() > deadline) reject(new Error("backend did not start"));
        else setTimeout(probe, 300);
      });
    })();
  });
}

function createWindow() {
  win = new BrowserWindow({
    width: 960, height: 860, minWidth: 680, minHeight: 620,
    title: "VM Deploy",
    icon: path.join(__dirname, "icon.png"),
    webPreferences: {
      contextIsolation: true,
      preload: path.join(__dirname, "preload.js"),
    },
  });
  win.loadURL(`http://127.0.0.1:${PORT}/`);
  win.on("closed", () => { win = null; });
}

app.whenReady().then(async () => {
  startBackend();
  try {
    await waitForPort(PORT);
    createWindow();
  } catch (e) {
    dialog.showErrorBox("VM Deploy",
      "The Python backend didn't start.\n\n" +
      "Make sure setup.sh has been run (creates .venv) or that python3 + Flask " +
      "are installed.\n\n" + e.message);
    app.quit();
  }

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (py) py.kill();
  if (process.platform !== "darwin") app.quit();
});

app.on("quit", () => { if (py) py.kill(); });
