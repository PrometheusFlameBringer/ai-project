"""Input parsing and validation. Raises ValueError with a friendly message."""
from datetime import date, datetime
from math import isfinite


def parse_amount(value, field="amount"):
    """Return a positive, finite float rounded to 2 decimals."""
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number")
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be greater than 0")
    return round(number, 2)


def parse_date(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError("date must be in YYYY-MM-DD format")


def parse_text(value, field, max_len=100):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required and must be a non-empty string")
    value = value.strip()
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