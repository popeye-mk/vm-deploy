// Preload runs in an isolated context before the page loads.
// The UI is a normal web page talking to the local Flask API, so it needs
// almost nothing here — we only expose a tiny, safe read-only bridge for the
// app version and platform, in case the UI wants to show them later.
const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("vmDeploy", {
  version: process.env.npm_package_version || "0.1.0",
  platform: process.platform,   // "linux" | "darwin"
});
