"""Athena CSV import: parse, preview, confirm. Stores only the minimum needed to text."""
import csv
import io
import json
import re
from datetime import date, time, timedelta

from . import messaging, parsing, security
from .security import new_token

MAX_BYTES = 5 * 1024 * 1024
REQUIRED = ("mobile_phone", "visit_date", "texting_consent")
YES_VALUES = {"yes", "y", "true", "1"}

# Column names we accept (lowercase, spaces and dashes turned into underscores).
FIELD_ALIASES = {
    "first_name": ["first_name", "first", "patient_first_name", "firstname"],
    "mobile_phone": ["mobile_phone", "mobile", "cell_phone", "cell", "phone", "patient_phone", "mobile_number"],
    "visit_date": ["visit_date", "date_of_service", "service_date", "appointment_date", "dos"],
    "visit_time": ["visit_time", "appointment_time", "time"],
    "texting_consent": ["texting_consent", "text_consent", "sms_consent", "consent"],
    "date_of_birth": ["date_of_birth", "dob", "birth_date", "birthdate"],
    "age": ["age", "patient_age"],
}
COUNT_KEYS = ["rows", "valid", "missing_phone", "bad_date", "opted_out", "no_consent",
              "minor", "duplicate", "recently_texted"]
COUNT_LABELS = {
    "rows": "Rows found",
    "valid": "Valid rows (will be texted)",
    "missing_phone": "Missing or bad phone number",
    "bad_date": "Missing or bad visit date",
    "opted_out": "Skipped: opted out (STOP)",
    "no_consent": "Skipped: no texting consent",
    "minor": "Skipped: under 18",
    "duplicate": "Duplicates (same phone and visit date)",
    "recently_texted": "Skipped: texted within the cooldown",
}


class ImportProblem(Exception):
    """Safe-to-show message about a bad file."""


def _norm_header(text: str) -> str:
    return re.sub(r"[\s\-]+", "_", text.strip().lower())


def map_columns(header: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, name in enumerate(header):
        found.setdefault(_norm_header(name), index)
    mapping = {}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias in found:
                mapping[field] = found[alias]
                break
    return mapping


def _parse_int(text: str):
    try:
        return int(text)
    except ValueError:
        return None


def parse_rows(content: bytes) -> list[dict]:
    if len(content) > MAX_BYTES:
        raise ImportProblem("That file is over 5 MB. Export a smaller date range.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header:
        raise ImportProblem("The file looks empty.")
    cols = map_columns(header)
    missing = [field for field in REQUIRED if field not in cols]
    if missing:
        raise ImportProblem(
            "These columns are missing: " + ", ".join(missing) + ". See docs/ATHENA_EXPORT.md."
        )
    rows = []
    for raw in reader:
        if not any(cell.strip() for cell in raw):
            continue

        def get(field: str) -> str:
            index = cols.get(field)
            return raw[index].strip() if index is not None and index < len(raw) else ""

        rows.append({
            "first_name": get("first_name")[:40] if "first_name" in cols else "",
            "phone": parsing.normalize_us_phone(get("mobile_phone")),
            "visit_date": parsing.parse_date(get("visit_date")),
            "visit_time": parsing.parse_time(get("visit_time")) if "visit_time" in cols else None,
            "consent": get("texting_consent").lower() in YES_VALUES,
            "dob": parsing.parse_date(get("date_of_birth")) if "date_of_birth" in cols else None,
            "age": _parse_int(get("age")) if "age" in cols else None,
        })
    return rows


def _to_json(rows: list[dict]) -> str:
    out = []
    for r in rows:
        out.append({
            **r,
            "visit_date": r["visit_date"].isoformat() if r["visit_date"] else None,
            "visit_time": r["visit_time"].strftime("%H:%M") if r["visit_time"] else None,
            "dob": r["dob"].isoformat() if r["dob"] else None,
        })
    return json.dumps(out)


def _from_json(text: str) -> list[dict]:
    rows = []
    for r in json.loads(text):
        rows.append({
            **r,
            "visit_date": date.fromisoformat(r["visit_date"]) if r["visit_date"] else None,
            "visit_time": time.fromisoformat(r["visit_time"]) if r["visit_time"] else None,
            "dob": date.fromisoformat(r["dob"]) if r["dob"] else None,
        })
    return rows


def _is_minor(r: dict, allow_minors: bool) -> bool:
    if allow_minors:
        return False
    if r["age"] is not None:
        return r["age"] < 18
    if r["dob"] is not None:
        visit = r["visit_date"]
        years = visit.year - r["dob"].year - ((visit.month, visit.day) < (r["dob"].month, r["dob"].day))
        return years < 18
    return False


def classify(conn, rows: list[dict], cfg, now) -> tuple[dict, list[dict]]:
    """Sorts each row into one count. Returns (counts, rows that will be texted)."""
    counts = {key: 0 for key in COUNT_KEYS}
    accepted: list[dict] = []
    seen_keys: set = set()
    seen_phones: set = set()
    cooldown_start = (now - timedelta(days=cfg.cooldown_days)).isoformat(timespec="seconds")
    for r in rows:
        counts["rows"] += 1
        if not r["phone"]:
            counts["missing_phone"] += 1
            continue
        if r["visit_date"] is None:
            counts["bad_date"] += 1
            continue
        h = security.phone_hash(r["phone"])
        if conn.execute("SELECT 1 FROM optouts WHERE phone_hash = ?", (h,)).fetchone():
            counts["opted_out"] += 1
            continue
        if not r["consent"]:
            counts["no_consent"] += 1
            continue
        if _is_minor(r, cfg.allow_minors):
            counts["minor"] += 1
            continue
        key = (h, r["visit_date"].isoformat())
        already = conn.execute(
            "SELECT 1 FROM visit_keys WHERE phone_hash = ? AND visit_date = ?", key
        ).fetchone()
        if key in seen_keys or already:
            counts["duplicate"] += 1
            continue
        recent = conn.execute(
            "SELECT 1 FROM text_history WHERE phone_hash = ? AND texted_at >= ?", (h, cooldown_start)
        ).fetchone()
        if h in seen_phones or recent:
            counts["recently_texted"] += 1
            continue
        seen_keys.add(key)
        seen_phones.add(h)
        accepted.append({**r, "phone_hash": h})
        counts["valid"] += 1
    return counts, accepted


def create_preview(conn, content: bytes, now) -> str:
    rows = parse_rows(content)
    token = new_token()
    conn.execute(
        "INSERT INTO pending_imports(token, payload_enc, created_at) VALUES (?, ?, ?)",
        (token, security.encrypt(_to_json(rows)), now.isoformat(timespec="seconds")),
    )
    return token


def _pending_rows(conn, token: str) -> list[dict]:
    pending = conn.execute("SELECT payload_enc FROM pending_imports WHERE token = ?", (token,)).fetchone()
    if pending is None:
        raise ImportProblem("This import was already used or has expired. Upload the file again.")
    return _from_json(security.decrypt(pending["payload_enc"]))


def preview(conn, token: str, cfg, now) -> dict:
    counts, _ = classify(conn, _pending_rows(conn, token), cfg, now)
    return counts


def confirm(conn, token: str, cfg, now, username: str) -> dict:
    rows = _pending_rows(conn, token)
    counts, accepted = classify(conn, rows, cfg, now)  # re-check: data may have changed since preview
    cur = conn.execute(
        "INSERT INTO imports(created_at, username, summary_json) VALUES (?, ?, ?)",
        (now.isoformat(timespec="seconds"), username, json.dumps(counts)),
    )
    for r in accepted:
        messaging.queue_initial(conn, r, cfg, now, cur.lastrowid)
    conn.execute("DELETE FROM pending_imports WHERE token = ?", (token,))
    return counts


def discard(conn, token: str) -> None:
    conn.execute("DELETE FROM pending_imports WHERE token = ?", (token,))
