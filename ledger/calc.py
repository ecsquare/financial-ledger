"""Calculations and time series. Everything here works by day.

An entry counts from its own date on, so figures for today never include money that is
still to come. All amounts are Decimal.
"""
import calendar
import datetime as dt
from decimal import Decimal

from .currency import from_db


def add_months(iso, n, day):
    """Date `n` months after `iso`, on `day` clamped to that month's length."""
    y, m = divmod(int(iso[:4]) * 12 + int(iso[5:7]) - 1 + n, 12)
    return dt.date(y, m + 1, min(day, calendar.monthrange(y, m + 1)[1])).isoformat()


def rows_with_balance(db, month="All", search=""):
    """All transactions in date order with running balance; then filtered for display."""
    out, bal = [], Decimal(0)
    for r in db.execute("SELECT id,date,description,category,method,kind,milli,notes "
                        "FROM tx ORDER BY date, id"):
        r = (*r[:6], from_db(r[6]), r[7])
        bal += r[6] if r[5] == "Income" else -r[6]
        if month != "All" and not r[1].startswith(month):
            continue
        if search and search.lower() not in " ".join(map(str, r[2:5] + r[7:])).lower():
            continue
        out.append(r + (bal,))
    return out


def up_to(rows, day):
    """The rows dated on or before `day` (a date)."""
    return [r for r in rows if r[1] <= day.isoformat()]


def balance_on(db, day):
    """Amount held at the end of `day` (a date). Later entries don't count yet."""
    return from_db(db.execute("SELECT COALESCE(SUM(CASE kind WHEN 'Income' THEN milli ELSE -milli END), 0) "
                              "FROM tx WHERE date <= ?", (day.isoformat(),)).fetchone()[0])


def months(db):
    return [m for (m,) in db.execute("SELECT DISTINCT substr(date,1,7) FROM tx ORDER BY 1 DESC")]


def category_totals(rows):
    """{(kind, category): amount} from rows_with_balance output."""
    t = {}
    for r in rows:
        t[(r[5], r[3])] = t.get((r[5], r[3]), Decimal(0)) + r[6]
    return t


def monthly_totals(rows, end=None):
    """[(month, in, out)], oldest first, from rows_with_balance output.
    Months without entries are included as zeros. `end` (YYYY-MM) is the last month to show."""
    zero = {"Income": Decimal(0), "Expense": Decimal(0)}
    t = {}
    for r in rows:
        if end is None or r[1][:7] <= end:
            t.setdefault(r[1][:7], dict(zero))[r[5]] += r[6]
    if not t:
        return []
    out, m, end = [], min(t), end or max(t)
    while m <= end:
        out.append((m, *t.get(m, zero).values()))
        m = add_months(m + "-01", 1, 1)[:7]
    return out
