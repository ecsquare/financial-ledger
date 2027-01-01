"""Tests for the data layer. Run: python3 -m unittest -v

Everything uses an in-memory or temporary database, never your ledger.db.
"""
import datetime as dt
import sqlite3
import tempfile
import unittest
from pathlib import Path

from ledger import data as ledger


class Parsing(unittest.TestCase):
    def test_amounts_become_cents(self):
        for text, cents in (("42.50", 4250), ("1,234.5", 123450), (" 7 ", 700), ("0.01", 1)):
            with self.subTest(text):
                self.assertEqual(ledger.parse_amount(text), cents)

    def test_bad_amounts_are_rejected(self):
        for text in ("", "abc", "0", "-5"):
            with self.subTest(text), self.assertRaises(ValueError):
                ledger.parse_amount(text)

    def test_dates(self):
        self.assertEqual(ledger.parse_date(" 2028-02-29 "), "2028-02-29")
        for text in ("", "31/12/2026", "2026-02-30", "2027-02-29"):
            with self.subTest(text), self.assertRaises(ValueError):
                ledger.parse_date(text)

    def test_money_format(self):
        self.assertEqual(ledger.money(123456), "1,234.56")
        self.assertEqual(ledger.money(-5), "-0.05")

    def test_add_months_clamps_to_month_length(self):
        for start, n, day, expected in (("2026-01-31", 1, 31, "2026-02-28"),
                                        ("2028-01-31", 1, 31, "2028-02-29"),
                                        ("2026-02-28", 1, 31, "2026-03-31"),
                                        ("2026-12-15", 1, 15, "2027-01-15")):
            with self.subTest(start):
                self.assertEqual(ledger.add_months(start, n, day), expected)


class Database(unittest.TestCase):
    def setUp(self):
        self.db = ledger.connect(":memory:")
        self.addCleanup(self.db.close)

    def add(self, date="2026-12-05", amount="10", kind="Expense", tx_id=None, repeat=False, **fields):
        row = {"date": date, "amount": amount, "kind": kind, "description": "Shop",
               "category": "Groceries", "method": "Cash", "notes": ""} | fields
        ledger.save(self.db, row, tx_id, repeat)

    def dates(self):
        return [r[1] for r in ledger.rows_with_balance(self.db)]


class Entries(Database):
    def test_blank_fields_get_defaults(self):
        self.add(description="  ", category="")
        row = ledger.rows_with_balance(self.db)[0]
        self.assertEqual((row[2], row[3]), ("(no description)", "Other"))

    def test_invalid_entry_saves_nothing(self):
        for bad in ({"date": "nope"}, {"amount": "abc"}, {"kind": "Transfer"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.add(repeat=True, **bad)
        self.assertEqual(self.dates(), [])
        self.assertEqual(self.db.execute("SELECT count(*) FROM rule").fetchone(), (0,))

    def test_edit_changes_only_that_entry(self):
        self.add(amount="10")
        self.add(amount="20")
        self.add(amount="15", description="Edited", tx_id=1)
        self.assertEqual([(r[2], r[6]) for r in ledger.rows_with_balance(self.db)],
                         [("Edited", 1500), ("Shop", 2000)])

    def test_delete_removes_only_that_entry(self):
        self.add(date="2026-12-01")
        self.add(date="2026-12-02")
        ledger.delete(self.db, 1)
        self.assertEqual(self.dates(), ["2026-12-02"])

    def test_quotes_and_sql_are_stored_as_text(self):
        text = "Bob's'); DROP TABLE tx;--"
        self.add(description=text)
        self.assertEqual(ledger.rows_with_balance(self.db)[0][2], text)

    def test_entries_are_still_there_after_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.db"
            self.db = ledger.connect(path)
            self.add()
            self.db.close()
            self.db = ledger.connect(path)
            self.assertEqual(self.dates(), ["2026-12-05"])
            self.db.close()


class Reports(Database):
    def setUp(self):
        super().setUp()
        self.add("2026-12-05", "30")  # saved out of date order on purpose
        self.add("2026-11-30", "100", "Income", category="Salary")
        self.add("2026-12-01", "10.10", notes="Birthday")

    def test_balance_follows_date_order(self):
        self.assertEqual([r[8] for r in ledger.rows_with_balance(self.db)], [10000, 8990, 5990])

    def test_month_view_keeps_earlier_balance(self):
        self.assertEqual([r[8] for r in ledger.rows_with_balance(self.db, "2026-12")], [8990, 5990])

    def test_search_ignores_case_and_covers_notes_and_category(self):
        self.assertEqual(len(ledger.rows_with_balance(self.db, search="BIRTHDAY")), 1)
        self.assertEqual(len(ledger.rows_with_balance(self.db, search="groceries")), 2)
        self.assertEqual(ledger.rows_with_balance(self.db, search="missing"), [])

    def test_totals_and_months(self):
        self.assertEqual(ledger.category_totals(ledger.rows_with_balance(self.db)),
                         {("Income", "Salary"): 10000, ("Expense", "Groceries"): 4010})
        self.assertEqual(ledger.months(self.db), ["2026-12", "2026-11"])


class Repeats(Database):
    def test_catches_up_once_and_recovers_from_short_months(self):
        self.add("2026-01-31", repeat=True)
        today = dt.date(2026, 4, 15)
        self.assertEqual(ledger.post_due(self.db, today), 2)
        self.assertEqual(self.dates(), ["2026-01-31", "2026-02-28", "2026-03-31"])
        self.assertEqual(ledger.post_due(self.db, today), 0)

    def test_added_on_the_due_day_not_before(self):
        self.add("2026-11-10", repeat=True)
        self.assertEqual(ledger.post_due(self.db, dt.date(2026, 12, 9)), 0)
        self.assertEqual(ledger.post_due(self.db, dt.date(2026, 12, 10)), 1)

    def test_normal_entries_do_not_repeat(self):
        self.add("2026-01-01")
        self.assertEqual(ledger.post_due(self.db, dt.date(2027, 1, 1)), 0)


if __name__ == "__main__":
    unittest.main()
