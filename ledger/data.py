"""Storage: the database, settings, CSV and reset. Calculations live in calc.py.

Amounts are whole thousandths (12.875 is 12875), so dinars are exact to the millime.
"""
import csv
import datetime as dt
import sqlite3
from decimal import Decimal, InvalidOperation
from contextlib import closing
from pathlib import Path

from .calc import add_months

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
CURRENCIES = {  # code: (symbol, decimals)
    "TND": ("DT ", 3), "DZD": ("DA ", 2), "LYD": ("LD ", 3), "MAD": ("DH ", 2), "KWD": ("KD ", 3),
    "JOD": ("JD ", 3), "BHD": ("BD ", 3), "EUR": ("€", 2), "USD": ("$", 2), "GBP": ("£", 2),
    "CHF": ("CHF ", 2), "CAD": ("CA$", 2),
}
DEFAULT_CURRENCY = "TND"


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
        milli INTEGER NOT NULL CHECK (milli > 0),
        notes TEXT NOT NULL DEFAULT '')""")
    db.execute("CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # monthly repeats: `day` is the original day of month, so 31st -> Feb 28 -> Mar 31
    db.execute("""CREATE TABLE IF NOT EXISTS rule (
        id INTEGER PRIMARY KEY,
        day INTEGER NOT NULL,
        next_date TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        method TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL,
        milli INTEGER NOT NULL,
        notes TEXT NOT NULL DEFAULT '')""")
    _convert_cents(db, path)
    return db


def _convert_cents(db, path):
    """Ledgers made before three decimals hold a `cents` column: back up, then multiply by ten."""
    old = [t for t in ("tx", "rule") if "cents" in [c[1] for c in db.execute(f"PRAGMA table_info({t})")]]
    if not old:
        return
    if str(path) != ":memory:":
        make_backup(db, Path(path).with_name(f"ledger-before-millimes-{dt.datetime.now():%Y-%m-%d-%H%M%S}.db"))
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    try:
        for t in old:
            db.execute(f"ALTER TABLE {t} RENAME COLUMN cents TO milli")
            db.execute(f"UPDATE {t} SET milli = milli * 10")
        db.commit()
    except BaseException:
        db.rollback()
        raise


def parse_amount(text, decimals=3):
    """'1,234.5' -> 1234500 thousandths. Raises ValueError on bad or non-positive input."""
    try:
        d = Decimal(text.replace(",", "").strip())
        if not d.is_finite():  # Decimal accepts "NaN" and "Infinity"
            raise InvalidOperation
        milli = int(d.quantize(Decimal(1).scaleb(-decimals)) * 1000)
    except InvalidOperation:
        raise ValueError("Amount must be a number, e.g. 42.50")
    if milli <= 0:  # checked after rounding, so tiny amounts are rejected too
        raise ValueError("Amount must be greater than zero")
    return milli


def parse_date(text):
    try:
        return dt.date.fromisoformat(text.strip()).isoformat()
    except ValueError:
        raise ValueError("Date must be YYYY-MM-DD, e.g. 2026-12-16")


def plain(milli, currency=DEFAULT_CURRENCY):
    """Just the number, for editing and CSV: 1234500 -> '1234.500'."""
    return f"{milli / 1000:.{CURRENCIES[currency][1]}f}"


def money(milli, currency=DEFAULT_CURRENCY):
    symbol, decimals = CURRENCIES[currency]
    return f"{'-' if milli < 0 else ''}{symbol}{abs(milli) / 1000:,.{decimals}f}"


def get_currency(db):
    row = db.execute("SELECT value FROM setting WHERE key='currency'").fetchone()
    return row[0] if row else DEFAULT_CURRENCY


def set_currency(db, code):
    """Changes the label only. Amounts are not converted."""
    if code not in CURRENCIES:
        raise ValueError("Unknown currency")
    db.execute("INSERT OR REPLACE INTO setting VALUES ('currency', ?)", (code,))
    db.commit()


def save(db, row, tx_id=None, repeat=False):
    """row: dict of form fields as strings. Validates, then inserts or updates.
    repeat=True also adds it again every month from the following month on."""
    vals = (parse_date(row["date"]), row["description"].strip() or "(no description)",
            row["category"].strip() or "Other", row["method"].strip(), row["kind"],
            parse_amount(row["amount"], CURRENCIES[get_currency(db)][1]), row["notes"].strip())
    if row["kind"] not in KINDS:
        raise ValueError("Type must be Income or Expense")
    if repeat:
        day = int(vals[0][8:])
        db.execute("INSERT INTO rule (day,next_date,description,category,method,kind,milli,notes) "
                   "VALUES (?,?,?,?,?,?,?,?)", (day, add_months(vals[0], 1, day)) + vals[1:])
    if tx_id is None:
        db.execute("INSERT INTO tx (date,description,category,method,kind,milli,notes) "
                   "VALUES (?,?,?,?,?,?,?)", vals)
    else:
        db.execute("UPDATE tx SET date=?,description=?,category=?,method=?,kind=?,milli=?,notes=? "
                   "WHERE id=?", vals + (tx_id,))
    db.commit()


def post_due(db, today=None):
    """Add every monthly repeat that has come due up to `today`. Returns how many were added."""
    today, added = (today or dt.date.today()).isoformat(), 0
    for rid, day, nxt, *vals in db.execute("SELECT id,day,next_date,description,category,method,"
                                           "kind,milli,notes FROM rule").fetchall():
        while nxt <= today:
            db.execute("INSERT INTO tx (date,description,category,method,kind,milli,notes) "
                       "VALUES (?,?,?,?,?,?,?)", (nxt, *vals))
            nxt, added = add_months(nxt, 1, day), added + 1
        db.execute("UPDATE rule SET next_date=? WHERE id=?", (nxt, rid))
    db.commit()
    return added


def delete(db, tx_id):
    db.execute("DELETE FROM tx WHERE id=?", (tx_id,))
    db.commit()


def write_csv(path, rows, currency):
    """Write rows from rows_with_balance to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Date", "Description", "Category", "Method", "Type", "Amount", "Notes", "Balance",
                    "Currency"])
        for r in rows:
            w.writerow([r[1], r[2], r[3], r[4], r[5], plain(r[6], currency), r[7], plain(r[8], currency),
                        currency])


def make_backup(db, path):
    open(path, "x").close()  # never overwrite an earlier backup
    with closing(sqlite3.connect(path)) as copy:
        db.backup(copy)


def reset(db, backup_path):
    """Copy the whole ledger to backup_path, then erase every entry and repeat.
    If the backup can't be made this raises, and nothing is erased."""
    make_backup(db, backup_path)
    with db:  # both tables are cleared, or neither
        db.execute("DELETE FROM tx")
        db.execute("DELETE FROM rule")
    db.execute("VACUUM")  # deleted rows otherwise stay readable inside the file
