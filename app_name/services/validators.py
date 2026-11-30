"""Input parsing and validation. Raises ValueError with a friendly message."""
import re
import unicodedata
from datetime import date, datetime
from math import isfinite

MAX_AMOUNT = 10_000_000            # largest accepted expense or allowance (PHP)
MIN_DATE = date(2000, 1, 1)
MAX_DATE = date(2100, 12, 31)
# Digits only, optional sign / decimal point / exponent. Rejects "1_000", "nan", "inf", "0x10".
_NUMBER_RE = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")


def parse_amount(value, field="amount"):
    """Return a float in the range 0.01 .. MAX_AMOUNT rounded to 2 decimals."""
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
    except (ValueError, OverflowError):      # OverflowError: absurdly large integers
        raise ValueError(f"{field} is too large")
    if not isfinite(number):
        raise ValueError(f"{field} must be a valid number")
    if number < 0:
        raise ValueError(f"{field} cannot be negative")
    number = round(number, 2)                # round BEFORE the zero check (0.004 -> 0.0)
    if number <= 0:
        raise ValueError(f"{field} must be at least 0.01")
    if number > MAX_AMOUNT:
        raise ValueError(f"{field} cannot be more than {MAX_AMOUNT:,}")
    return number


def parse_date(value):
    """Return a zero-padded YYYY-MM-DD string between MIN_DATE and MAX_DATE."""
    if not isinstance(value, str):
        raise ValueError("date must be text in YYYY-MM-DD format")
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("date must be a real calendar date in YYYY-MM-DD format")
    if not MIN_DATE <= parsed <= MAX_DATE:
        raise ValueError("date must be between 2000-01-01 and 2100-12-31")
    return parsed.isoformat()                # always zero-padded


def _clean_text(value):
    """Collapse whitespace and drop invisible/control characters (e.g. zero-width spaces)."""
    text = " ".join(value.split())
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    return " ".join(text.split())


def parse_text(value, field, max_len=100):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = _clean_text(value)
    if not value:
        raise ValueError(f"{field} cannot be empty")
    if len(value) > max_len:
        raise ValueError(f"{field} must be at most {max_len} characters")
    return value


def clean_expense_fields(data, partial=False):
    """Validate an expense payload.

    partial=False (POST): description, amount and category are required;
                          date defaults to today.
    partial=True  (PUT):  only the supplied fields are validated.
    """
    result = {}
    if not partial:
        missing = [f for f in ("description", "amount", "category") if f not in data]
        if missing:
            raise ValueError("missing field(s): " + ", ".join(missing))

    if "description" in data:
        result["description"] = parse_text(data["description"], "description", 120)
    if "amount" in data:
        result["amount"] = parse_amount(data["amount"])
    if "category" in data:
        result["category"] = parse_text(data["category"], "category", 40).title()
    if "date" in data and data["date"] not in (None, ""):
        result["date"] = parse_date(data["date"])
    elif not partial:
        result["date"] = date.today().isoformat()
    return result