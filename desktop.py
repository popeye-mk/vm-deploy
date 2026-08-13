#!/usr/bin/env python3
"""Desktop entrypoint — run VM Deploy as a native window on the host.

Reuses the exact same Flask app + web UI, but opens it in a real desktop
window (via pywebview) instead of a browser tab. Meant to run *on the
OptiPlex itself* (needs a display / GTK or Qt backend).

    python desktop.py

For headless / remote access, use `python app.py` and open the browser
instead — that path is unchanged.
"""
import socket
import threading
import time

import webview  # pip install pywebview ; needs pygobject+gtk or pyqt on host

from app import app
from config import BIND_PORT


def _free_port(preferred):
    """Use the configured port if free, else grab any open one."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", preferred))
        s.close()
        return preferred
    except OSError:
        s.close()
        s2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s2.bind(("127.0.0.1", 0))
        port = s2.getsockname()[1]
        s2.close()
        return port


def _wait_until_up(port, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def main():
    port = _free_port(BIND_PORT)

    def serve():
        # Flask's dev server is fine for a single-user desktop app.
        app.run(host="127.0.0.1", port=port, debug=False,
                use_reloader=False, threaded=True)

    threading.Thread(target=serve, daemon=True).start()
    _wait_until_up(port)

    webview.create_window(
        "VM Deploy",
        f"http://127.0.0.1:{port}/",
        width=900, height=820, min_size=(640, 600),
    )
    webview.start()  # blocks until the window is closed


if __name__ == "__main__":
    main()
