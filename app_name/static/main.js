/* Student Expense Tracker: frontend logic (served from /static/app.js). */
"use strict";

/* ---------- Config ---------- */
const API = "/api";
const YELLOW_AT = 60;   // % of allowance spent where the bar turns yellow
const RED_AT = 85;      // % of allowance spent where the bar turns red
const peso = new Intl.NumberFormat("en-PH", { style: "currency", currency: "PHP" });

const TONES = {
  green:  { bar: "bg-emerald-500", pill: "bg-emerald-100 text-emerald-900" },
  yellow: { bar: "bg-amber-400",   pill: "bg-amber-100 text-amber-900" },
  red:    { bar: "bg-red-600",     pill: "bg-red-100 text-red-900" }
};
const BAR_BASE = "h-full rounded-full transition-all duration-500 motion-reduce:transition-none";
const PILL_BASE = "inline-block rounded-full px-3 py-1 font-medium";
const DEFAULT_CATEGORIES = ["Food", "Transport", "Books", "Supplies", "Entertainment", "Rent", "Other"];

const $ = (id) => document.getElementById(id);
const state = { category: "", editingId: null, pendingDelete: null };

/* ---------- Helpers ---------- */
function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function todayLocal() {
  return new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in local time
}

function fmtDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-PH", { month: "short", day: "numeric", year: "numeric" });
}

function toneFor(pct) {
  if (pct >= RED_AT) return "red";
  if (pct >= YELLOW_AT) return "yellow";
  return "green";
}

let toastTimer;
function toast(message, isError) {
  const t = $("toast");
  t.textContent = message;
  t.classList.remove("hidden", "bg-ink", "bg-red-700");
  t.classList.add(isError ? "bg-red-700" : "bg-ink");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.add("hidden"), 3500);
}

async function api(path, method = "GET", body) {
  let res;
  try {
    res = await fetch(API + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined
    });
  } catch (err) {
    const offline = new Error("Can't reach the server. Check that the Flask app is running.");
    offline.status = 0;
    throw offline;
  }
  let data = null;
  try { data = await res.json(); } catch (err) { /* non-JSON response */ }
  if (!res.ok) {
    const raw = (data && data.error) || "Something went wrong. Try again.";
    const failure = new Error(raw.charAt(0).toUpperCase() + raw.slice(1) + (/[.!?]$/.test(raw) ? "" : "."));
    failure.status = res.status;
    throw failure;
  }
  if (data === null) throw new Error("The server sent an unexpected response. Try again.");
  return data;
}


/* ---------- Input validation (NEW, paste after the Helpers section) ---------- */
const MAX_AMOUNT = 10000000;           // keep in sync with MAX_AMOUNT in validators.py
const MIN_YEAR = 2000, MAX_YEAR = 2100;

// Collapse whitespace and drop invisible characters (zero-width spaces, control codes).
function cleanText(value) {
  return value.replace(/\s+/g, " ").replace(/\p{C}/gu, "").replace(/\s+/g, " ").trim();
}

// Reads a peso amount from a number input. Returns { value } or { error }.
function readMoney(input, noun) {
  const raw = input.value.trim();
  if (input.validity && input.validity.badInput) return { error: "The " + noun + " must be a number, like 150 or 150.50." };
  if (raw === "") return { error: "Enter an " + noun + "." };
  const n = Number(raw);
  if (!Number.isFinite(n)) return { error: "That " + noun + " isn't a valid number." };
  if (n < 0) return { error: "The " + noun + " can't be negative. Enter a positive amount." };
  if (n === 0) return { error: "The " + noun + " can't be zero. Enter at least ₱0.01." };
  if (n > MAX_AMOUNT) return { error: "That's more than ₱10,000,000. Check for extra zeros." };
  const cents = Math.round(n * 100);
  if (cents === 0) return { error: "The " + noun + " must be at least ₱0.01." };
  if (Math.abs(n * 100 - cents) > 1e-6) return { error: "Use at most 2 decimal places (centavos), like 150.25." };
  return { value: cents / 100 };
}

function flagField(input, on) {
  input.setAttribute("aria-invalid", on ? "true" : "false");
  ["!border-red-600", "!ring-2", "!ring-red-200"].forEach((c) => input.classList.toggle(c, on));
}

function clearFormErrors() {
  setFormError("");
  ["description", "amount", "category", "date"].forEach((id) => flagField($(id), false));
}

function setBudgetError(msg) {
  $("budgetError").textContent = msg || "";
  flagField($("budgetInput"), Boolean(msg));
}

// Checks the whole expense form. Returns { body } when valid, or { input, message } for the first problem.
function validateExpense() {
  const description = cleanText($("description").value);
  const category = cleanText($("category").value);
  const date = $("date").value;

  if (!description) return { input: $("description"), message: "Enter what you spent on. The name can't be blank." };
  if (description.length > 120) return { input: $("description"), message: "Keep the name to 120 characters or fewer." };

  const money = readMoney($("amount"), "amount");
  if (money.error) return { input: $("amount"), message: money.error };

  if (!category) return { input: $("category"), message: "Enter or pick a category, like Food or Transport." };
  if (category.length > 40) return { input: $("category"), message: "Keep the category to 40 characters or fewer." };

  const year = parseInt(date, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || year < MIN_YEAR || year > MAX_YEAR) {
    return { input: $("date"), message: "Pick a valid date between " + MIN_YEAR + " and " + MAX_YEAR + "." };
  }
  return { body: { description, amount: money.value, category, date } };
}


/* ---------- Rendering: allowance and progress bar ---------- */
function renderBudget(b) {
  const fill = $("meterFill");
  const pill = $("statusPill");
  const meter = $("meter");

  if (!b.limit || b.status === "not_set") {
    $("remainingLabel").textContent = "Left to spend";
    $("remaining").textContent = "—";
    $("budgetLine").textContent = "No allowance set yet.";
    fill.style.width = "0%";
    fill.className = BAR_BASE + " " + TONES.green.bar;
    meter.setAttribute("aria-valuenow", "0");
    pill.className = PILL_BASE + " bg-slate-100 text-slate-700";
    pill.textContent = "Set your allowance to start tracking.";
    $("pctLabel").textContent = "0%";
    return;
  }

  // A missing or non-finite number must never reach the bar width or aria-valuenow.
  const pct = Number.isFinite(b.percent_used) ? Math.max(b.percent_used, 0) : 0;
  const remaining = Number.isFinite(b.remaining) ? b.remaining : 0;
  const spent = Number.isFinite(b.spent) ? b.spent : 0;
  const tone = toneFor(pct);
  const over = remaining < 0;

  $("remainingLabel").textContent = over ? "Over your allowance by" : "Left to spend";
  $("remaining").textContent = peso.format(Math.abs(remaining));
  $("budgetLine").textContent = peso.format(spent) + " spent of " + peso.format(b.limit);

  fill.style.width = Math.min(pct, 100) + "%";
  fill.className = BAR_BASE + " " + TONES[tone].bar;
  meter.setAttribute("aria-valuenow", String(Math.min(Math.round(pct), 100)));
  $("pctLabel").textContent = pct > 999 ? "999%+" : Math.round(pct) + "%";

  let message;
  if (over) message = "You're over your allowance. Time to hold off on spending.";
  else if (tone === "red") message = "Almost out: only " + peso.format(remaining) + " left.";
  else if (tone === "yellow") message = "Watch your spending. " + Math.round(pct) + "% of your allowance is used.";
  else message = "On track. You're well within your allowance.";
  pill.className = PILL_BASE + " " + TONES[tone].pill;
  pill.textContent = message;

  if (document.activeElement !== $("budgetInput")) $("budgetInput").value = b.limit;
}


/* ---------- Rendering: category filter buttons ---------- */
function renderFilters(summary) {
  const box = $("filters");
  box.replaceChildren();

  const make = (label, value, amount) => {
    const active = state.category === value;
    const btn = el(
      "button",
      "shrink-0 rounded-full border px-4 min-h-[40px] text-sm font-medium transition-colors " +
        (active ? "bg-ink text-white border-ink" : "bg-white border-line hover:bg-slate-100"),
      label
    );
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(active));
    if (amount !== undefined) {
      btn.append(el("span", "ml-2 text-xs tabular-nums " + (active ? "text-white/80" : "text-slate-500"), peso.format(amount)));
    }
    btn.addEventListener("click", () => { state.category = value; refresh(); });
    box.append(btn);
  };

  make("All", "", summary.total);
  Object.keys(summary.by_category).forEach((c) => make(c, c, summary.by_category[c]));

  // Suggestions for the category input
  const names = new Set([...DEFAULT_CATEGORIES, ...Object.keys(summary.by_category)]);
  const dl = $("categoryOptions");
  dl.replaceChildren();
  names.forEach((n) => { const o = document.createElement("option"); o.value = n; dl.append(o); });
}

/* ---------- Rendering: expense table and phone cards ---------- */
function actionButtons(e) {
  const wrap = el("div", "flex gap-2");
  const edit = el("button", "btn btn-ghost btn-sm", "Edit");
  edit.type = "button";
  edit.setAttribute("aria-label", "Edit " + e.description);
  edit.addEventListener("click", () => startEdit(e));
  const del = el("button", "btn btn-ghost btn-sm text-red-700 hover:bg-red-50", "Delete");
  del.type = "button";
  del.setAttribute("aria-label", "Delete " + e.description);
  del.addEventListener("click", () => askDelete(e));
  wrap.append(edit, del);
  return wrap;
}

function renderExpenses(data) {
  $("totalAll").textContent = peso.format(data.total);
  $("subtotal").textContent = peso.format(data.subtotal);
  $("subtotalLabel").textContent = "Showing: " + (state.category || "All") + " (" + data.count + ")";

  const rows = $("rows");
  const cards = $("cardList");
  rows.replaceChildren();
  cards.replaceChildren();

  const empty = data.expenses.length === 0;
  $("emptyState").classList.toggle("hidden", !empty);
  $("tableWrap").classList.toggle("!hidden", empty);  // base classes: hidden md:block
  cards.classList.toggle("hidden", empty);

  if (empty) {
    $("emptyState").textContent = state.category
      ? "No " + state.category + " expenses yet. Pick another category or add one."
      : "No expenses yet. Add your first one using the form.";
    return;
  }

  data.expenses.forEach((e) => {
    // table row
    const tr = el("tr", "border-t border-line");
    tr.append(
      el("td", "px-5 py-3 whitespace-nowrap text-sm text-slate-600", fmtDate(e.date)),
      el("td", "px-3 py-3 font-medium", e.description),
      el("td", "px-3 py-3 text-sm", e.category),
      el("td", "px-3 py-3 text-right font-semibold tabular-nums whitespace-nowrap", peso.format(e.amount))
    );
    const actions = el("td", "px-5 py-3");
    const aw = actionButtons(e);
    aw.classList.add("justify-end");
    actions.append(aw);
    tr.append(actions);
    rows.append(tr);

    // phone card
    const li = el("li", "p-4");
    const top = el("div", "flex items-start justify-between gap-3");
    top.append(
      el("p", "font-medium break-words min-w-0", e.description),
      el("p", "font-semibold tabular-nums whitespace-nowrap", peso.format(e.amount))
    );
    const meta = el("p", "text-sm text-slate-600 mt-1", e.category + " · " + fmtDate(e.date));
    const bar = el("div", "mt-3");
    bar.append(actionButtons(e));
    li.append(top, meta, bar);
    cards.append(li);
  });
}

/* ---------- Data loading ---------- */
async function refresh() {
  try {
    const [budget, summary] = await Promise.all([api("/budget"), api("/summary")]);
    if (state.category && !(state.category in summary.by_category)) state.category = "";
    const list = await api("/expenses" + (state.category ? "?category=" + encodeURIComponent(state.category) : ""));
    renderBudget(budget);
    renderFilters(summary);
    renderExpenses(list);
  } catch (err) {
    toast(err.message, true);
  }
}

/* ---------- Add / edit form ---------- */
function setFormError(msg) { $("formError").textContent = msg || ""; }

function resetForm() {
  state.editingId = null;
  $("expenseForm").reset();
  $("date").value = todayLocal();
  $("formTitle").textContent = "Add expense";
  $("saveBtn").textContent = "Add expense";
  $("cancelBtn").classList.add("hidden");
  clearFormErrors();
}

function startEdit(e) {
  state.editingId = e.id;
  $("description").value = e.description;
  $("amount").value = e.amount;
  $("category").value = e.category;
  $("date").value = e.date;
  $("formTitle").textContent = "Edit expense";
  $("saveBtn").textContent = "Save changes";
  $("cancelBtn").classList.remove("hidden");
  clearFormErrors();
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("formSection").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  $("description").focus({ preventScroll: true });
}

$("expenseForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  clearFormErrors();

  const check = validateExpense();
  if (check.message) {                       // blocked: show why, highlight the field, focus it
    setFormError(check.message);
    flagField(check.input, true);
    check.input.focus();
    return;
  }

  const saveBtn = $("saveBtn");
  saveBtn.disabled = true;
  try {
    const editing = state.editingId !== null;
    const res = editing
      ? await api("/expenses/" + state.editingId, "PUT", check.body)
      : await api("/expenses", "POST", check.body);
    const over = res.budget && res.budget.status === "over";
    toast((editing ? "Changes saved." : "Expense added.") + (over ? " You're over your allowance." : ""), false);
    resetForm();
    await refresh();
  } catch (err) {
    if (err.status === 404) {                // the record was removed elsewhere
      toast("That expense no longer exists, so the list was refreshed.", true);
      resetForm();
      await refresh();
    } else {
      setFormError(err.message);
    }
  } finally {
    saveBtn.disabled = false;
  }
});

["description", "amount", "category", "date"].forEach((id) => $(id).addEventListener("input", clearFormErrors));


$("cancelBtn").addEventListener("click", resetForm);

/* ---------- Allowance form ---------- */
$("budgetForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  setBudgetError("");

  const money = readMoney($("budgetInput"), "allowance");
  if (money.error) {                         // blocked: nothing is sent to the server
    setBudgetError(money.error);
    $("budgetInput").focus();
    return;
  }

  const btn = $("budgetBtn");
  btn.disabled = true;
  try {
    await api("/budget", "PUT", { limit: money.value });
    toast("Allowance set to " + peso.format(money.value) + ".", false);
    await refresh();
  } catch (err) {
    setBudgetError(err.message);
  } finally {
    btn.disabled = false;
  }
});

$("budgetInput").addEventListener("input", () => setBudgetError(""));

/* ---------- Delete with confirmation ---------- */
const dialog = $("confirmDialog");

function askDelete(e) {
  state.pendingDelete = e;
  $("confirmText").textContent = e.description + " (" + peso.format(e.amount) + ") will be removed from your records.";
  dialog.showModal();
}

dialog.addEventListener("close", async () => {
  const choice = dialog.returnValue;
  dialog.returnValue = "";
  const target = state.pendingDelete;
  state.pendingDelete = null;
  if (choice !== "delete" || !target) return;
  try {
    await api("/expenses/" + target.id, "DELETE");
    if (state.editingId === target.id) resetForm();
    toast("Expense deleted.", false);
    await refresh();
  } catch (err) {
    toast(err.message, true);
  }
});

/* ---------- Start ---------- */
resetForm();
refresh();
