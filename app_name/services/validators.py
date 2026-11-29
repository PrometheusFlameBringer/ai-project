"""Input parsing and validation. Raises ValueError with a friendly message."""
import re
import unicodedata
from datetime import date, datetime
from math import isfinite

MAX_AMOUNT = 10_000_000
MIN_DATE = date(2000, 1, 1)
MAX_DATE = date(2100, 12, 31)

_NUMBER_RE = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")

def parse_amount(value, field="amount"):
    """Return a positive, finite float in 0.01 .. MAX_AMOUNT rounded to 2 decimals."""
    hint = f"{field} must be a number, for example 150 or 150.50"
    if isinstance(value, bool) or value is None:
        raise ValueError(hint)
    if isinstance(value, str):
        value = value.strip()
        if not _NUMBER_RE.fullmatch(value):
            raise ValueError(hint)
    elif not isinstance(value, (int, float)):
        raise ValueError(hint)
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{field} is too large or not a valid number")
    if not isfinite(number):
        raise ValueError(f"{field} must be a valid number")
    if number < 0:
        raise ValueError(f"{field} cannot be negative")
    number = round(number, 2)
    if number <= 0:
        raise ValueError(f"{field} must be at least 0.01")
    if number > MAX_AMOUNT:
        raise ValueError(f"{field} cannot be more than {MAX_AMOUNT:,}")
    return number


def parse_date(value):
    """Return a zero-padded YYYY-MM-DD string between MIN_DATE and MAX_DATE."""
    if not isinstance(value, str):
        raise ValueError("date must be in YYYY-MM-DD format")
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("date must be in YYYY-MM-DD format")
    if not MIN_DATE <= parsed <= MAX_DATE:
        raise ValueError("date must be between 2000-01-01 and 2100-12-31")
    return parsed.isoformat()


def _clean_text(value):
    """Collapse whitespace and strip control/invisible Unicode characters."""
    text = "".join(ch for ch in value if unicodedata.category(ch)[0] != "C")
    return " ".join(text.split())


def parse_text(value, field, max_len=100):
    if not isinstance(value, str):
        raise ValueError(f"{field} is required and must be a non-empty string")
    value = _clean_text(value)
    if not value:
        raise ValueError(f"{field} is required and must be a non-empty string")
    if len(value) > max_len:
        raise ValueError(f"{field} must be at most {max_len} characters")
    return value
