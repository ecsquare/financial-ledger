"""Storage: the database, settings, CSV and reset. Calculations live in calc.py.

Amounts are Decimal everywhere except inside the file; see to_db in currency.py.
"""
import csv
import datetime as dt
import sqlite3
from contextlib import closing
from pathlib import Path

from .calc import add_months
from .currency import CURRENCIES, DEFAULT_CURRENCY, from_db, parse_amount, plain, to_db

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
        milli INTEGER NOT NULL CHECK (milli > 0),
        notes TEXT NOT NULL DEFAULT '')""")
    db.execute("CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # saved in the file, so editing DEFAULT_CURRENCY later can't relabel an existing ledger
    db.execute("INSERT OR IGNORE INTO setting VALUES ('currency', ?)", (DEFAULT_CURRENCY,))
    db.commit()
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


def parse_date(text):
    try:
        return dt.date.fromisoformat(text.strip()).isoformat()
    except ValueError:
        raise ValueError("Date must be YYYY-MM-DD, e.g. 2026-12-16")


def get_currency(db):
    return db.execute("SELECT value FROM setting WHERE key='currency'").fetchone()[0]


def is_empty(db):
    return not db.execute("SELECT EXISTS (SELECT 1 FROM tx) OR EXISTS (SELECT 1 FROM rule)").fetchone()[0]


def set_currency(db, code):
    """Only while the ledger is empty, so amounts in different currencies never mix."""
    if code not in CURRENCIES:
        raise ValueError("Unknown currency")
    if not is_empty(db):
        raise ValueError("The currency is fixed once you have entries. Reset the ledger to change it.")
    db.execute("UPDATE setting SET value=? WHERE key='currency'", (code,))
    db.commit()


def save(db, row, tx_id=None, repeat=False):
    """row: dict of form fields as strings. Validates, then inserts or updates.
    repeat=True also adds it again every month from the following month on."""
    vals = (parse_date(row["date"]), row["description"].strip() or "(no description)",
            row["category"].strip() or "Other", row["method"].strip(), row["kind"],
            to_db(parse_amount(row["amount"], get_currency(db))), row["notes"].strip())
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


def get_entry(db, tx_id):
    """(date, description, category, method, kind, amount, notes)"""
    *start, milli, notes = db.execute("SELECT date,description,category,method,kind,milli,notes "
                                      "FROM tx WHERE id=?", (tx_id,)).fetchone()
    return *start, from_db(milli), notes


def get_repeats(db):
    """[(id, day, description, category, kind, amount, next date)]"""
    return [(*r[:5], from_db(r[5]), r[6]) for r in db.execute(
        "SELECT id,day,description,category,kind,milli,next_date FROM rule ORDER BY day")]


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
