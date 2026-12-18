"""Practice settings stored in the local database. Defaults are safe: demo mode, texting paused until a review link is added."""
import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TEMPLATE = (
    "Hi {first_name}, thanks for visiting {practice_name}. We would love your honest feedback. "
    "Please leave a review here: {review_link} Reply STOP to opt out."
)
DEFAULT_REMINDER = (
    "Hi {first_name}, this is a friendly reminder from {practice_name}. If you have a moment, "
    "we would appreciate your honest feedback: {review_link} Reply STOP to opt out."
)
ALLOWED_PLACEHOLDERS = {"first_name", "practice_name", "review_link"}

DEFAULTS = {
    "practice_name": "Your Practice",
    "review_link": "",
    "send_delay_hours": "2",
    "reminder_enabled": "1",
    "reminder_days": "2",
    "send_start_hour": "9",
    "send_end_hour": "19",
    "cooldown_days": "90",
    "retention_days": "30",
    "allow_minors": "0",
    "timezone": "America/New_York",
    "live_mode": "0",
    "paused": "0",
    "message_template": DEFAULT_TEMPLATE,
    "reminder_template": DEFAULT_REMINDER,
}


@dataclass
class Settings:
    practice_name: str
    review_link: str
    send_delay_hours: int
    reminder_enabled: bool
    reminder_days: int
    send_start_hour: int
    send_end_hour: int
    cooldown_days: int
    retention_days: int
    allow_minors: bool
    timezone: str
    live_mode: bool
    paused: bool
    message_template: str
    reminder_template: str

    def now(self) -> datetime:
        return datetime.now(ZoneInfo(self.timezone)).replace(tzinfo=None, microsecond=0)


def raw_values(conn) -> dict:
    raw = dict(DEFAULTS)
    for row in conn.execute("SELECT key, value FROM settings"):
        raw[row["key"]] = row["value"]
    return raw


def load(conn) -> Settings:
    raw = raw_values(conn)
    return Settings(
        practice_name=raw["practice_name"],
        review_link=raw["review_link"],
        send_delay_hours=int(raw["send_delay_hours"]),
        reminder_enabled=raw["reminder_enabled"] == "1",
        reminder_days=int(raw["reminder_days"]),
        send_start_hour=int(raw["send_start_hour"]),
        send_end_hour=int(raw["send_end_hour"]),
        cooldown_days=int(raw["cooldown_days"]),
        retention_days=int(raw["retention_days"]),
        allow_minors=raw["allow_minors"] == "1",
        timezone=raw["timezone"],
        live_mode=raw["live_mode"] == "1",
        paused=raw["paused"] == "1",
        message_template=raw["message_template"],
        reminder_template=raw["reminder_template"],
    )


def save(conn, values: dict) -> None:
    for key, value in values.items():
        conn.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )


def template_problems(template: str) -> list[str]:
    problems = []
    if "{review_link}" not in template:
        problems.append("The message must include {review_link} so patients get the review link.")
    if "stop" not in template.lower():
        problems.append("The message must say STOP so patients can opt out.")
    for name in re.findall(r"\{(\w+)\}", template):
        if name not in ALLOWED_PLACEHOLDERS:
            problems.append(f"Unknown placeholder {{{name}}}. Allowed: first_name, practice_name, review_link.")
    if len(template) > 480:
        problems.append("The message is too long. Keep it under 480 characters.")
    return problems


def _int_field(form, key, low, high, label, errors):
    raw = str(form.get(key, "")).strip()
    try:
        value = int(raw)
    except ValueError:
        errors.append(f"{label} must be a whole number.")
        return 0
    if not low <= value <= high:
        errors.append(f"{label} must be between {low} and {high}.")
    return value


def validate_form(form) -> tuple[dict, list[str]]:
    """Checks the settings form. Returns (values to save as strings, error messages)."""
    errors: list[str] = []
    values: dict[str, str] = {}

    practice = str(form.get("practice_name", "")).strip()[:80]
    if not practice:
        errors.append("Practice name cannot be empty.")
    values["practice_name"] = practice

    link = str(form.get("review_link", "")).strip()
    if link and not link.lower().startswith(("https://", "http://")):
        errors.append("The Google review link must start with https://")
    values["review_link"] = link

    values["send_delay_hours"] = str(_int_field(form, "send_delay_hours", 0, 72, "Send delay (hours)", errors))
    values["reminder_days"] = str(_int_field(form, "reminder_days", 1, 14, "Reminder after (days)", errors))
    start = _int_field(form, "send_start_hour", 0, 23, "Earliest sending hour", errors)
    end = _int_field(form, "send_end_hour", 1, 23, "Latest sending hour", errors)
    if start and end and start >= end:
        errors.append("The earliest sending hour must be before the latest sending hour.")
    values["send_start_hour"] = str(start)
    values["send_end_hour"] = str(end)
    values["cooldown_days"] = str(_int_field(form, "cooldown_days", 1, 365, "Cooldown (days)", errors))
    values["retention_days"] = str(_int_field(form, "retention_days", 1, 365, "Keep records (days)", errors))

    tz = str(form.get("timezone", "")).strip()
    try:
        ZoneInfo(tz)
        values["timezone"] = tz
    except (ZoneInfoNotFoundError, ValueError):
        errors.append("Time zone not recognized. Example: America/New_York")

    values["reminder_enabled"] = "1" if form.get("reminder_enabled") else "0"
    values["allow_minors"] = "1" if form.get("allow_minors") else "0"

    for key, label in (("message_template", "Message"), ("reminder_template", "Reminder message")):
        text = str(form.get(key, "")).strip()
        values[key] = text
        for problem in template_problems(text):
            errors.append(f"{label}: {problem}")
    return values, errors
