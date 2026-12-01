"""Date helpers: strict ISO parse, month math, review state."""
import calendar
import re
from datetime import date

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(text):
    """Return a date for a strict YYYY-MM-DD string, else None."""
    if not isinstance(text, str) or not _ISO.match(text.strip()):
        return None
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def add_months(d, months):
    """Move d by months. Clamp the day to the last day of the target month."""
    year, month0 = divmod(d.year * 12 + d.month - 1 + months, 12)
    month = month0 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def review_due(effective, cycle_months):
    return add_months(effective, cycle_months)


def days_left(due, today):
    """Calendar days from today to the due date. Negative means overdue."""
    return (due - today).days


def review_state(left, window):
    """Return "overdue", "soon", or None."""
    if left < 0:
        return "overdue"
    if left <= window:
        return "soon"
    return None
