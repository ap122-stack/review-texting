"""Audit log. Records WHAT happened, never patient details."""
from datetime import datetime


def record(conn, username: str | None, action: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log(created_at, username, action, detail) VALUES (?, ?, ?, ?)",
        (datetime.now().isoformat(timespec="seconds"), username, action, detail[:300]),
    )
