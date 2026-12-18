"""Deletes patient-linked rows after the retention period. Opt-outs are never deleted."""
from datetime import timedelta

from . import audit
from .messaging import iso


def run(conn, cfg, now) -> int:
    cutoff = iso(now - timedelta(days=cfg.retention_days))
    deleted = conn.execute("DELETE FROM messages WHERE created_at < ?", (cutoff,)).rowcount
    conn.execute("DELETE FROM visit_keys WHERE created_at < ?", (cutoff,))
    conn.execute("DELETE FROM pending_imports WHERE created_at < ?", (iso(now - timedelta(days=1)),))
    # Text history is hashes + dates only. Kept for the cooldown window, then removed.
    conn.execute("DELETE FROM text_history WHERE texted_at < ?", (iso(now - timedelta(days=cfg.cooldown_days)),))
    if deleted:
        audit.record(conn, None, "retention_cleanup", f"deleted {deleted} message rows")
    return deleted
