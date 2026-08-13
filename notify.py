"""Digest notifications over email (msmtp) and/or webhook (spec sections 4, 22)."""
import json
import subprocess
import urllib.request

from config import NOTIFY_EMAIL, NOTIFY_WEBHOOK


def _send_email(subject, body):
    if not NOTIFY_EMAIL:
        return
    msg = f"To: {NOTIFY_EMAIL}\nSubject: {subject}\n\n{body}\n"
    try:
        # Reuse msmtp already configured on the host for rkhunter/ClamAV alerts.
        subprocess.run(["msmtp", NOTIFY_EMAIL], input=msg, text=True,
                       timeout=30, check=False)
    except (subprocess.SubprocessError, OSError):
        pass


def _send_webhook(text):
    if not NOTIFY_WEBHOOK:
        return
    try:
        data = json.dumps({"text": text}).encode()
        req = urllib.request.Request(
            NOTIFY_WEBHOOK, data=data,
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15)
    except (urllib.error.URLError, OSError):
        pass


def notify_batch_complete(fleet, created, failed, ips=None):
    """Single end-of-run digest instead of per-VM spam."""
    ips = ips or {}
    lines = [f"Fleet '{fleet}' deploy finished.",
             f"Created: {len(created)}  Failed: {len(failed)}", ""]
    for name in created:
        ip = ips.get(name, "pending")
        lines.append(f"  ✓ {name}  {ip}")
    for name, err in failed:
        lines.append(f"  ✗ {name}  {err}")
    body = "\n".join(lines)
    subject = f"[vm-deploy] {fleet}: {len(created)} up, {len(failed)} failed"
    _send_email(subject, body)
    _send_webhook(body)
    return body
