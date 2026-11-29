"""HTTP layer: routes only. Business logic lives in services/."""
from flask import Blueprint, jsonify, render_template, request

from .services import store
from .services.validators import clean_expense_fields, parse_amount

api = Blueprint("api", __name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def error(message, status=400):
    return jsonify({"error": message}), status


def get_json_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------
@api.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Expenses: GET / POST / PUT / DELETE
# ---------------------------------------------------------------------------
@api.route("/api/expenses", methods=["GET"])
def list_expenses():
    """List expenses. Optional filter: /api/expenses?category=Food"""
    category = request.args.get("category")
    return jsonify(store.list_expenses(category))


@api.route("/api/expenses/<int:expense_id>", methods=["GET"])
def get_expense(expense_id):
    expense = store.get_expense(expense_id)
    if not expense:
        return error("expense not found", 404)
    return jsonify(expense)


@api.route("/api/expenses", methods=["POST"])
def add_expense():
    data = get_json_object()
    if data is None:
        return error("request body must be a JSON object")
    try:
        fields = clean_expense_fields(data)
    except ValueError as exc:
        return error(str(exc))
    expense, budget = store.create_expense(fields)
    return jsonify({"expense": expense, "budget": budget}), 201


@api.route("/api/expenses/<int:expense_id>", methods=["PUT"])
def edit_expense(expense_id):
    data = get_json_object()
    if data is None:
        return error("request body must be a JSON object")
    try:
        fields = clean_expense_fields(data, partial=True)
    except ValueError as exc:
        return error(str(exc))
    if not fields:
        return error("no valid fields supplied to update")
    result = store.update_expense(expense_id, fields)
    if result is None:
        return error("expense not found", 404)
    expense, budget = result
    return jsonify({"expense": expense, "budget": budget})


@api.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    result = store.delete_expense(expense_id)
    if result is None:
        return error("expense not found", 404)
    expense, budget = result
    return jsonify({"deleted": expense, "budget": budget})


# ---------------------------------------------------------------------------
# Totals / subtotals
# ---------------------------------------------------------------------------
@api.route("/api/summary", methods=["GET"])
def summary():
    """Overall total plus a subtotal for every category."""
    return jsonify(store.summary())


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------
@api.route("/api/budget", methods=["GET"])
def get_budget():
    """Return the budget limit and how much of it has been used."""
    return jsonify(store.budget_status())


@api.route("/api/budget", methods=["PUT", "POST"])
def set_budget():
    data = get_json_object()
    if data is None or "limit" not in data:
        return error("JSON body with a 'limit' field is required")
    try:
        limit = parse_amount(data["limit"], field="limit")
    except ValueError as exc:
        return error(str(exc))
    return jsonify(store.set_budget_limit(limit))


# ---------------------------------------------------------------------------
# JSON error handlers (registered app-wide)
# ---------------------------------------------------------------------------
@api.app_errorhandler(400)
def bad_request(_):
    return error("bad request", 400)


@api.app_errorhandler(413)
def payload_too_large(_):
    return error("request is too large", 413)

@api.app_errorhandler(404)
def not_found(_):
    return error("resource not found", 404)


@api.app_errorhandler(405)
def method_not_allowed(_):
    return error("method not allowed", 405)


@api.app_errorhandler(500)
def server_error(_):
    return error("internal server error", 500)