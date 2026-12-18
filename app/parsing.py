"""Turns messy CSV text into phone numbers, dates and times."""
import re
from datetime import date, datetime, time

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%m-%d-%Y")
TIME_FORMATS = ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I:%M:%S %p")


def normalize_us_phone(raw) -> str | None:
    """Returns E.164 (+1XXXXXXXXXX) for a valid US number, or None."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if text.startswith("+") and not re.sub(r"\D", "", text).startswith("1"):
        return None  # not a US/Canada number
    digits = re.sub(r"\D", "", text)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return None
    if digits[0] in "01" or digits[3] in "01":  # NANP rule: area code and exchange never start with 0 or 1
        return None
    return "+1" + digits


def parse_date(raw) -> date | None:
    text = str(raw or "").strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_time(raw) -> time | None:
    text = str(raw or "").strip().upper()
    if not text:
        return None
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None
