"""When texts go out. All times are local practice time, stored as naive datetimes."""
from datetime import date, datetime, time, timedelta


def in_window(t: datetime, start_h: int, end_h: int) -> bool:
    return start_h <= t.hour < end_h


def next_window(t: datetime, start_h: int, end_h: int) -> datetime:
    """Moves a time forward to the next moment inside the allowed sending hours."""
    if t.hour < start_h:
        return t.replace(hour=start_h, minute=0, second=0, microsecond=0)
    if t.hour >= end_h:
        return (t + timedelta(days=1)).replace(hour=start_h, minute=0, second=0, microsecond=0)
    return t.replace(microsecond=0)


def initial_send_at(visit_date: date, visit_time: time | None, now: datetime,
                    delay_hours: int, start_h: int, end_h: int) -> datetime:
    """Visit time (noon if unknown) plus the delay. Never earlier than now. Inside sending hours."""
    base = datetime.combine(visit_date, visit_time or time(12, 0)) + timedelta(hours=delay_hours)
    return next_window(max(base, now), start_h, end_h)


def reminder_send_at(sent_at: datetime, reminder_days: int, start_h: int, end_h: int) -> datetime:
    return next_window(sent_at + timedelta(days=reminder_days), start_h, end_h)
