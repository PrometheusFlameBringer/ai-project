"""
In-memory data store. Everything lives in Python memory and resets when
the server restarts. A Lock keeps access thread-safe.
"""
from threading import Lock

_lock = Lock()
_expenses = {}              # {id: {"id", "description", "amount", "category", "date"}}
_next_id = 1
_budget = {"limit": 500.00}  # the student's allowance / budget limit
WARNING_THRESHOLD = 0.80     # warn at 80% of budget used

SAMPLE_EXPENSES = [
    ("Lunch at canteen", 4.50, "Food", "2026-11-02"),
    ("Bus pass (weekly)", 15.00, "Transport", "2026-11-03"),
    ("Calculus textbook", 62.99, "Books", "2026-11-05"),
    ("Movie night", 12.00, "Entertainment", "2026-11-08"),
    ("Groceries", 38.25, "Food", "2026-11-10"),
    ("Notebook & pens", 9.75, "Supplies", "2026-11-12"),
    ("Coffee with classmates", 6.40, "Food", "2026-11-15"),
    ("Train ticket home", 28.00, "Transport", "2026-11-20"),
]


# ---------------------------------------------------------------------------
# Internal helpers (callers must already hold _lock)
# ---------------------------------------------------------------------------
def _total_of(items):
    return round(sum(e["amount"] for e in items), 2)


def _budget_status():
    spent = _total_of(_expenses.values())
    limit = _budget["limit"]
    if limit is None or limit <= 0:
        return {"limit": limit, "spent": spent, "remaining": None,
                "percent_used": None, "status": "not_set",
                "message": "No budget has been set."}
    ratio = spent / limit
    remaining = round(limit - spent, 2)
    if ratio > 1:
        status, msg = "over", f"Over budget by {abs(remaining):.2f}!"
    elif ratio >= WARNING_THRESHOLD:
        status, msg = "warning", f"Careful: {ratio * 100:.0f}% of your budget is used."
    else:
        status, msg = "ok", f"You are within budget with {remaining:.2f} left."
    return {"limit": limit, "spent": spent, "remaining": remaining,
            "percent_used": round(ratio * 100, 1), "status": status, "message": msg}


def _add(fields):
    global _next_id
    expense = {"id": _next_id, **fields}
    _expenses[_next_id] = expense
    _next_id += 1
    return expense


# ---------------------------------------------------------------------------
# Public API used by routes.py
# ---------------------------------------------------------------------------
def seed_data():
    """Load test records (only if the store is empty)."""
    with _lock:
        if _expenses:
            return
        for description, amount, category, day in SAMPLE_EXPENSES:
            _add({"description": description, "amount": amount,
                  "category": category, "date": day})


def list_expenses(category=None):
    """Return expenses (newest first), optionally filtered by category."""
    wanted = (category or "").strip().lower()      # "   " now means "no filter"
    with _lock:
        items = list(_expenses.values())
        if wanted:
            items = [e for e in items if e["category"].lower() == wanted]
        items.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
        return {
            "expenses": [dict(e) for e in items],
            "count": len(items),
            "category": (category or "").strip() or "All",
            "subtotal": _total_of(items),
            "total": _total_of(_expenses.values()),
        }


def get_expense(expense_id):
    with _lock:
        expense = _expenses.get(expense_id)
        return dict(expense) if expense else None


def create_expense(fields):
    """Add an expense. Returns (expense, budget_status)."""
    with _lock:
        expense = _add(fields)
        return dict(expense), _budget_status()


def update_expense(expense_id, fields):
    """Edit an expense. Returns (expense, budget_status) or None if not found."""
    with _lock:
        expense = _expenses.get(expense_id)
        if not expense:
            return None
        expense.update(fields)
        return dict(expense), _budget_status()


def delete_expense(expense_id):
    """Delete an expense. Returns (deleted_expense, budget_status) or None."""
    with _lock:
        expense = _expenses.pop(expense_id, None)
        if not expense:
            return None
        return expense, _budget_status()


def summary():
    """Overall total plus a subtotal per category."""
    with _lock:
        by_category = {}
        for e in _expenses.values():
            by_category[e["category"]] = round(by_category.get(e["category"], 0) + e["amount"], 2)
        return {
            "total": _total_of(_expenses.values()),
            "count": len(_expenses),
            "by_category": dict(sorted(by_category.items())),
        }


def budget_status():
    with _lock:
        return _budget_status()


def set_budget_limit(limit):
    with _lock:
        _budget["limit"] = limit
        return _budget_status()
