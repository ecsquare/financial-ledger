"""Storage and calculations. No window code here, so all of it can be tested."""
import calendar
import csv
import datetime as dt
import sqlite3
from decimal import Decimal, InvalidOperation
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "ledger.db"  # the project folder
CATEGORIES = [
    "Salary", "Other Income", "Housing / Rent", "Utilities", "Groceries", "Transport",
    "Dining Out", "Health", "Gym / Fitness", "Insurance", "Subscriptions", "Shopping", "Entertainment",
    "Work", "Education", "Family Support", "Children", "Pets", "Travel", "Savings / Investments", "Other",
]
CAT_ICONS = {
    "Salary": "💼", "Other Income": "🎁", "Housing / Rent": "🏠", "Utilities": "💡",
    "Groceries": "🛒", "Transport": "🚌", "Dining Out": "🍽️", "Health": "🩺", "Gym / Fitness": "💪", "Insurance": "🛡️",
    "Subscriptions": "🔁", "Shopping": "🛍️", "Entertainment": "🎬", "Education": "🎓",
    "Work": "💻", "Family Support": "🤝", "Children": "🧸", "Pets": "🐾",
    "Travel": "✈️", "Savings / Investments": "📈", "Other": "📦",
}
METHODS = ["Cash", "Debit card", "Credit card", "Bank transfer", "Direct debit", "Other"]
KINDS = ["Expense", "Income"]


# ---------- data ----------

def connect(path=DB_PATH):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS tx (
        id INTEGER PRIMARY KEY,
        date TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        method TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL CHECK (kind IN ('Income','Expense')),
        cents INTEGER NOT NULL CHECK (cents > 0),
        notes TEXT NOT NULL DEFAULT '')""")
    # monthly repeats: `day` is the original day of month, so 31st -> Feb 28 -> Mar 31
    db.execute("""CREATE TABLE IF NOT EXISTS rule (
        id INTEGER PRIMARY KEY,
        day INTEGER NOT NULL,
        next_date TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        method TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL,
        cents INTEGER NOT NULL,
        notes TEXT NOT NULL DEFAULT '')""")
    return db


def parse_amount(text):
    """'1,234.50' -> 123450 cents. Raises ValueError on bad or non-positive input."""
    try:
        d = Decimal(text.replace(",", "").strip())
        if not d.is_finite():  # Decimal accepts "NaN" and "Infinity"
            raise InvalidOperation
        cents = int((d * 100).quantize(Decimal("1")))
    except InvalidOperation:
        raise ValueError("Amount must be a number, e.g. 42.50")
    if cents <= 0:  # checked after rounding, so 0.001 is rejected too
        raise ValueError("Amount must be greater than zero")
    return cents


def parse_date(text):
    try:
        return dt.date.fromisoformat(text.strip()).isoformat()
    except ValueError:
        raise ValueError("Date must be YYYY-MM-DD, e.g. 2026-12-16")


def money(cents):
    return f"{cents / 100:,.2f}"


def add_months(iso, n, day):
    """Date `n` months after `iso`, on `day` clamped to that month's length."""
    y, m = divmod(int(iso[:4]) * 12 + int(iso[5:7]) - 1 + n, 12)
    return dt.date(y, m + 1, min(day, calendar.monthrange(y, m + 1)[1])).isoformat()


def save(db, row, tx_id=None, repeat=False):
    """row: dict of form fields as strings. Validates, then inserts or updates.
    repeat=True also adds it again every month from the following month on."""
    vals = (parse_date(row["date"]), row["description"].strip() or "(no description)",
            row["category"].strip() or "Other", row["method"].strip(), row["kind"],
            parse_amount(row["amount"]), row["notes"].strip())
    if row["kind"] not in KINDS:
        raise ValueError("Type must be Income or Expense")
    if repeat:
        day = int(vals[0][8:])
        db.execute("INSERT INTO rule (day,next_date,description,category,method,kind,cents,notes) "
                   "VALUES (?,?,?,?,?,?,?,?)", (day, add_months(vals[0], 1, day)) + vals[1:])
    if tx_id is None:
        db.execute("INSERT INTO tx (date,description,category,method,kind,cents,notes) "
                   "VALUES (?,?,?,?,?,?,?)", vals)
    else:
        db.execute("UPDATE tx SET date=?,description=?,category=?,method=?,kind=?,cents=?,notes=? "
                   "WHERE id=?", vals + (tx_id,))
    db.commit()


def post_due(db, today=None):
    """Add every monthly repeat that has come due up to `today`. Returns how many were added."""
    today, added = (today or dt.date.today()).isoformat(), 0
    for rid, day, nxt, *vals in db.execute("SELECT id,day,next_date,description,category,method,"
                                           "kind,cents,notes FROM rule").fetchall():
        while nxt <= today:
            db.execute("INSERT INTO tx (date,description,category,method,kind,cents,notes) "
                       "VALUES (?,?,?,?,?,?,?)", (nxt, *vals))
            nxt, added = add_months(nxt, 1, day), added + 1
        db.execute("UPDATE rule SET next_date=? WHERE id=?", (nxt, rid))
    db.commit()
    return added


def delete(db, tx_id):
    db.execute("DELETE FROM tx WHERE id=?", (tx_id,))
    db.commit()


def rows_with_balance(db, month="All", search=""):
    """All transactions in date order with running balance; then filtered for display."""
    out, bal = [], 0
    for r in db.execute("SELECT id,date,description,category,method,kind,cents,notes "
                        "FROM tx ORDER BY date, id"):
        bal += r[6] if r[5] == "Income" else -r[6]
        if month != "All" and not r[1].startswith(month):
            continue
        if search and search.lower() not in " ".join(map(str, r[2:5] + r[7:])).lower():
            continue
        out.append(r + (bal,))
    return out


def months(db):
    return [m for (m,) in db.execute("SELECT DISTINCT substr(date,1,7) FROM tx ORDER BY 1 DESC")]


def category_totals(rows):
    """{(kind, category): cents} from rows_with_balance output."""
    t = {}
    for r in rows:
        t[(r[5], r[3])] = t.get((r[5], r[3]), 0) + r[6]
    return t


def monthly_totals(rows, end=None):
    """[(month, cents in, cents out)], oldest first, from rows_with_balance output.
    Months without entries are included as zeros. `end` (YYYY-MM) is the last month to show."""
    t = {}
    for r in rows:
        if end is None or r[1][:7] <= end:
            t.setdefault(r[1][:7], {"Income": 0, "Expense": 0})[r[5]] += r[6]
    if not t:
        return []
    out, m, end = [], min(t), end or max(t)
    while m <= end:
        out.append((m, *t.get(m, {"Income": 0, "Expense": 0}).values()))
        m = add_months(m + "-01", 1, 1)[:7]
    return out


def write_csv(path, rows):
    """Write rows from rows_with_balance to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Date", "Description", "Category", "Method", "Type", "Amount", "Notes", "Balance"])
        for r in rows:
            w.writerow([r[1], r[2], r[3], r[4], r[5], f"{r[6] / 100:.2f}", r[7], f"{r[8] / 100:.2f}"])


def reset(db, backup_path):
    """Copy the whole ledger to backup_path, then erase every entry and repeat.
    If the backup can't be made this raises, and nothing is erased."""
    open(backup_path, "x").close()  # never overwrite an earlier backup
    with closing(sqlite3.connect(backup_path)) as copy:
        db.backup(copy)
    with db:  # both tables are cleared, or neither
        db.execute("DELETE FROM tx")
        db.execute("DELETE FROM rule")
    db.execute("VACUUM")  # deleted rows otherwise stay readable inside the file
