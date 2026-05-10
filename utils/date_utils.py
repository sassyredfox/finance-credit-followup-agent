from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional, Union

DateLike = Union[str, date, datetime]
COMMON_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y")


def safe_today(tz: timezone = timezone.utc) -> date:
    """Return today's date using a timezone-aware clock."""
    return datetime.now(tz).date()


def parse_date(value: Optional[DateLike]) -> Optional[date]:
    """Parse a date from supported formats without raising exceptions."""
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text)
        except ValueError:
            try:
                return datetime.fromisoformat(text).date()
            except ValueError:
                for fmt in COMMON_FORMATS:
                    try:
                        return datetime.strptime(text, fmt).date()
                    except ValueError:
                        continue
    return None


def format_date(value: Optional[date], fmt: str = "%Y-%m-%d") -> str:
    """Format a date for UI display."""
    if not value:
        return ""
    return value.strftime(fmt)


def calculate_days_overdue(due_date: Optional[DateLike], today: Optional[date] = None) -> Optional[int]:
    """Calculate overdue days, clamping non-overdue values to zero."""
    parsed = parse_date(due_date)
    if parsed is None:
        return None
    reference = today or safe_today()
    days = (reference - parsed).days
    return days if days > 0 else 0


def is_overdue(due_date: Optional[DateLike], today: Optional[date] = None) -> bool:
    """Return True when the invoice is overdue."""
    days = calculate_days_overdue(due_date, today=today)
    return bool(days and days > 0)
