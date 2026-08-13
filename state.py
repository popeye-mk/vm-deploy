"""SQLite state tracking + idempotency (spec section 5)."""
import sqlite3
from datetime import datetime

from config import DB_PATH


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vms (
            name TEXT PRIMARY KEY,
            fleet TEXT,
            mode TEXT,
            source_image TEXT,
            host TEXT DEFAULT 'local',
            ip TEXT,
            tags TEXT,
            created_at TEXT,
            status TEXT
        )
    """)
    # migrate older DBs that predate the host column
    cols = [r[1] for r in conn.execute("PRAGMA table_info(vms)").fetchall()]
    if "host" not in cols:
        conn.execute("ALTER TABLE vms ADD COLUMN host TEXT DEFAULT 'local'")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT,
            action TEXT,
            target TEXT,
            source_ip TEXT,
            detail TEXT
        )
    """)
    conn.commit()
    conn.close()


def record_vm(name, fleet, mode, source_image, status="created", ip=None,
              tags="", host="local"):
    conn = _conn()
    conn.execute(
        "INSERT OR REPLACE INTO vms "
        "(name, fleet, mode, source_image, host, ip, tags, created_at, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (name, fleet, mode, source_image, host, ip, tags,
         datetime.utcnow().isoformat(timespec="seconds"), status),
    )
    conn.commit()
    conn.close()


def update_vm(name, **fields):
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    conn = _conn()
    conn.execute(f"UPDATE vms SET {cols} WHERE name=?",
                 (*fields.values(), name))
    conn.commit()
    conn.close()


def delete_vm(name):
    conn = _conn()
    conn.execute("DELETE FROM vms WHERE name=?", (name,))
    conn.commit()
    conn.close()


def get_vm(name):
    conn = _conn()
    row = conn.execute("SELECT * FROM vms WHERE name=?", (name,)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_vms(fleet=None):
    conn = _conn()
    if fleet:
        rows = conn.execute("SELECT * FROM vms WHERE fleet=? ORDER BY name",
                            (fleet,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM vms ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def existing_names(fleet=None):
    """Set of VM names already recorded — powers idempotent re-runs."""
    return {v["name"] for v in list_vms(fleet)}


def log_action(action, target, source_ip="", detail=""):
    conn = _conn()
    conn.execute(
        "INSERT INTO audit (ts, action, target, source_ip, detail) "
        "VALUES (?, ?, ?, ?, ?)",
        (datetime.utcnow().isoformat(timespec="seconds"),
         action, target, source_ip, detail),
    )
    conn.commit()
    conn.close()


def list_audit(limit=200):
    conn = _conn()
    rows = conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?",
                        (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
