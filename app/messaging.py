"""Queueing, sending, reminders, STOP handling and the test text."""
import math
import threading
from datetime import datetime

from . import db, parsing, scheduling, security, settings as settings_mod, sms

STOP_WORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
_queue_lock = threading.Lock()  # the web page and the background worker never send at the same time


class MessagingProblem(Exception):
    """Safe-to-show message for staff."""


def iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def render(template: str, first_name: str | None, practice_name: str, review_link: str) -> str:
    return (
        template.replace("{first_name}", first_name or "there")
        .replace("{practice_name}", practice_name)
        .replace("{review_link}", review_link)
    )


def segment_info(text: str) -> tuple[int, int]:
    """(characters, SMS segments). Plain text: 160 characters per segment, 153 when split."""
    n = len(text)
    return n, 1 if n <= 160 else math.ceil(n / 153)


def is_opted_out(conn, phone_hash: str) -> bool:
    return conn.execute("SELECT 1 FROM optouts WHERE phone_hash = ?", (phone_hash,)).fetchone() is not None


def add_optout(conn, e164: str, source: str, now: datetime) -> None:
    h = security.phone_hash(e164)
    conn.execute(
        "INSERT OR IGNORE INTO optouts(phone_hash, phone_last4, source, created_at) VALUES (?, ?, ?, ?)",
        (h, e164[-4:], source, iso(now)),
    )
    # Cancel anything still waiting for this number.
    conn.execute("UPDATE messages SET status = 'opted_out' WHERE phone_hash = ? AND status = 'queued'", (h,))


def _insert_message(conn, *, kind, e164, first_name, send_at, now, import_id=None, parent_id=None) -> int:
    cur = conn.execute(
        """INSERT INTO messages (kind, status, phone_hash, phone_enc, phone_last4, first_name_enc,
               import_id, parent_id, send_at, created_at)
           VALUES (?, 'queued', ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            kind,
            security.phone_hash(e164),
            security.encrypt(e164),
            e164[-4:],
            security.encrypt(first_name) if first_name else None,
            import_id,
            parent_id,
            iso(send_at),
            iso(now),
        ),
    )
    return cur.lastrowid


def queue_initial(conn, r: dict, cfg, now: datetime, import_id: int) -> None:
    """Called for each accepted row when staff confirm an import."""
    send_at = scheduling.initial_send_at(
        r["visit_date"], r["visit_time"], now, cfg.send_delay_hours, cfg.send_start_hour, cfg.send_end_hour
    )
    _insert_message(conn, kind="initial", e164=r["phone"], first_name=r["first_name"],
                    send_at=send_at, now=now, import_id=import_id)
    conn.execute(
        "INSERT OR IGNORE INTO visit_keys(phone_hash, visit_date, created_at) VALUES (?, ?, ?)",
        (r["phone_hash"], r["visit_date"].isoformat(), iso(now)),
    )
    conn.execute("INSERT INTO text_history(phone_hash, texted_at) VALUES (?, ?)", (r["phone_hash"], iso(now)))


def deliver(conn, m, cfg, now: datetime, sender) -> None:
    """Sends one queued message (or records that it was skipped). Caller holds the queue lock."""
    if is_opted_out(conn, m["phone_hash"]):
        conn.execute("UPDATE messages SET status = 'opted_out' WHERE id = ?", (m["id"],))
        return
    e164 = security.decrypt(m["phone_enc"])
    first = security.decrypt(m["first_name_enc"]) if m["first_name_enc"] else None
    template = cfg.reminder_template if m["kind"] == "reminder" else cfg.message_template
    body = render(template, first, cfg.practice_name, cfg.review_link)
    try:
        provider_id = sender.send(e164, body)
    except sms.SmsError as exc:
        conn.execute("UPDATE messages SET status = 'failed', error = ? WHERE id = ?", (str(exc), m["id"]))
        return
    conn.execute(
        "UPDATE messages SET status = 'sent', mode = ?, provider_id = ?, sent_at = ?, error = NULL WHERE id = ?",
        (sender.mode, provider_id, iso(now), m["id"]),
    )
    if m["kind"] == "initial" and cfg.reminder_enabled:
        _insert_message(
            conn, kind="reminder", e164=e164, first_name=first,
            send_at=scheduling.reminder_send_at(now, cfg.reminder_days, cfg.send_start_hour, cfg.send_end_hour),
            now=now, import_id=m["import_id"], parent_id=m["id"],
        )


def process_due(now: datetime | None = None) -> int:
    """Sends every queued message that is due, if texting is on, inside sending hours.
    `now` is only passed by tests; the app uses the practice clock."""
    with _queue_lock:
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
            now = now or cfg.now()
            if cfg.paused or not cfg.review_link or not scheduling.in_window(now, cfg.send_start_hour, cfg.send_end_hour):
                return 0
            ids = [r["id"] for r in conn.execute(
                "SELECT id FROM messages WHERE status = 'queued' AND send_at <= ? ORDER BY send_at, id LIMIT 200",
                (iso(now),),
            )]
        done = 0
        for message_id in ids:
            with db.tx() as conn:
                cfg = settings_mod.load(conn)
                if cfg.paused:
                    break
                m = conn.execute("SELECT * FROM messages WHERE id = ? AND status = 'queued'", (message_id,)).fetchone()
                if m is None:
                    continue
                deliver(conn, m, cfg, now, sms.get_sender(cfg.live_mode))
                done += 1
        return done


def send_test_text(conn, cfg, raw_phone: str, now: datetime) -> str:
    """Sends one test text to a staff-entered number. Returns 'demo' or 'live'."""
    e164 = parsing.normalize_us_phone(raw_phone)
    if not e164:
        raise MessagingProblem("That phone number does not look right. Use a 10-digit US number.")
    if is_opted_out(conn, security.phone_hash(e164)):
        raise MessagingProblem("That number has opted out, so no text can be sent to it.")
    if not cfg.review_link:
        raise MessagingProblem("Add your Google review link in Settings first.")
    sender = sms.get_sender(cfg.live_mode)
    with _queue_lock:
        message_id = _insert_message(conn, kind="test", e164=e164, first_name=None, send_at=now, now=now)
        m = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        deliver(conn, m, cfg, now, sender)
    return sender.mode


def handle_inbound(conn, from_raw: str, text: str, now: datetime) -> str:
    """Handles a text sent TO the practice number. STOP is permanent. START does not undo it."""
    e164 = parsing.normalize_us_phone(from_raw)
    if not e164:
        return "ignored"
    words = (text or "").strip().upper().split()
    if words and words[0].strip(".,!") in STOP_WORDS:
        add_optout(conn, e164, "sms_stop", now)
        return "opted_out"
    return "ignored"


def handle_webhook(conn, body: dict, now: datetime) -> str:
    data = body.get("data") or {}
    event = data.get("event_type", "")
    payload = data.get("payload") or {}
    if event == "message.received":
        sender = (payload.get("from") or {}).get("phone_number", "")
        return handle_inbound(conn, sender, payload.get("text", ""), now)
    if event in ("message.finalized", "message.sent"):
        provider_id = payload.get("id")
        statuses = [str(t.get("status", "")) for t in payload.get("to", []) if isinstance(t, dict)]
        if provider_id and "delivered" in statuses:
            conn.execute(
                "UPDATE messages SET status = 'delivered', delivered_at = ? WHERE provider_id = ?",
                (iso(now), provider_id),
            )
            return "delivered"
        if provider_id and any(s in ("delivery_failed", "sending_failed") for s in statuses):
            conn.execute(
                "UPDATE messages SET status = 'failed', error = 'Carrier reported delivery failure' "
                "WHERE provider_id = ?", (provider_id,),
            )
            return "failed"
    return "ignored"


def retry_failed(conn, message_id: int, now: datetime) -> bool:
    cur = conn.execute(
        "UPDATE messages SET status = 'queued', send_at = ?, error = NULL WHERE id = ? AND status = 'failed'",
        (iso(now), message_id),
    )
    return cur.rowcount == 1


def cancel_queued(conn, message_id: int) -> bool:
    cur = conn.execute("UPDATE messages SET status = 'cancelled' WHERE id = ? AND status = 'queued'", (message_id,))
    return cur.rowcount == 1


def dashboard_counts(conn, now: datetime) -> dict:
    today = now.date().isoformat()
    def one(sql, args=()):
        return conn.execute(sql, args).fetchone()[0]
    return {
        "queued": one("SELECT COUNT(*) FROM messages WHERE status = 'queued' AND kind != 'test'"),
        "sent_today": one(
            "SELECT COUNT(*) FROM messages WHERE status IN ('sent','delivered') AND sent_at LIKE ?", (today + "%",)
        ),
        "failed": one("SELECT COUNT(*) FROM messages WHERE status = 'failed'"),
        "optouts": one("SELECT COUNT(*) FROM optouts"),
        "imports_today": one("SELECT COUNT(*) FROM imports WHERE created_at LIKE ?", (today + "%",)),
    }

