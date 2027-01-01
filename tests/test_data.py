"""Tests for storage. Run: python3 -m unittest -v

Everything uses an in-memory or temporary database, never your ledger.db.
"""
import csv
import datetime as dt
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from ledger import calc, data
from tests import Database


class Dates(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(data.parse_date(" 2028-02-29 "), "2028-02-29")
        for text in ("", "31/12/2026", "2026-02-30", "2027-02-29"):
            with self.subTest(text), self.assertRaises(ValueError):
                data.parse_date(text)


class Entries(Database):
    def test_blank_fields_get_defaults(self):
        self.add(description="  ", category="")
        row = calc.rows_with_balance(self.db)[0]
        self.assertEqual((row[2], row[3]), ("(no description)", "Other"))

    def test_invalid_entry_saves_nothing(self):
        for bad in ({"date": "nope"}, {"amount": "abc"}, {"amount": "0.0001"}, {"kind": "Transfer"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.add(repeat=True, **bad)
        self.assertEqual(self.dates(), [])
        self.assertEqual(self.db.execute("SELECT count(*) FROM rule").fetchone(), (0,))

    def test_edit_changes_only_that_entry(self):
        self.add(amount="10")
        self.add(amount="20")
        self.add(amount="15", description="Edited", tx_id=1)
        self.assertEqual([(r[2], r[6]) for r in calc.rows_with_balance(self.db)],
                         [("Edited", 15), ("Shop", 20)])

    def test_amounts_come_back_as_exact_decimals(self):
        self.add(amount="12.875", repeat=True)
        for amount in (data.get_entry(self.db, 1)[5], data.get_repeats(self.db)[0][5],
                       calc.rows_with_balance(self.db)[0][6]):
            self.assertIsInstance(amount, Decimal)
            self.assertEqual(amount, Decimal("12.875"))

    def test_delete_removes_only_that_entry(self):
        self.add(date="2026-12-01")
        self.add(date="2026-12-02")
        data.delete(self.db, 1)
        self.assertEqual(self.dates(), ["2026-12-02"])

    def test_quotes_and_sql_are_stored_as_text(self):
        text = "Bob's'); DROP TABLE tx;--"
        self.add(description=text)
        self.assertEqual(calc.rows_with_balance(self.db)[0][2], text)

    def test_entries_are_still_there_after_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.db"
            self.db = data.connect(path)
            self.add()
            self.db.close()
            self.db = data.connect(path)
            self.assertEqual(self.dates(), ["2026-12-05"])
            self.db.close()


class Currency(Database):
    def test_starts_as_tunisian_dinar_and_can_change_while_empty(self):
        self.assertEqual(data.get_currency(self.db), "TND")
        data.set_currency(self.db, "USD")
        data.set_currency(self.db, "GBP")
        self.assertEqual(data.get_currency(self.db), "GBP")

    def test_unknown_currency_is_rejected(self):
        with self.assertRaises(ValueError):
            data.set_currency(self.db, "XXX")
        self.assertEqual(data.get_currency(self.db), "TND")

    def test_fixed_once_there_is_an_entry_or_a_repeat(self):
        self.add(repeat=True)
        with self.assertRaises(ValueError):
            data.set_currency(self.db, "EUR")
        data.delete(self.db, 1)  # the monthly repeat is still there
        with self.assertRaises(ValueError):
            data.set_currency(self.db, "EUR")
        self.assertEqual(data.get_currency(self.db), "TND")

    def test_can_change_again_after_a_reset(self):
        self.add()
        with tempfile.TemporaryDirectory() as folder:
            data.reset(self.db, Path(folder) / "backup.db")
        data.set_currency(self.db, "EUR")
        self.add(amount="12.876")
        self.assertEqual(data.get_entry(self.db, 1)[5], Decimal("12.88"))


class OldLedgers(unittest.TestCase):
    """Files from before three decimals stored cents."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "ledger.db"
        old = sqlite3.connect(self.path)
        old.executescript("""
            CREATE TABLE tx (id INTEGER PRIMARY KEY, date TEXT NOT NULL, description TEXT NOT NULL,
                category TEXT NOT NULL, method TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL,
                cents INTEGER NOT NULL CHECK (cents > 0), notes TEXT NOT NULL DEFAULT '');
            CREATE TABLE rule (id INTEGER PRIMARY KEY, day INTEGER NOT NULL, next_date TEXT NOT NULL,
                description TEXT NOT NULL, category TEXT NOT NULL, method TEXT NOT NULL DEFAULT '',
                kind TEXT NOT NULL, cents INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '');
            INSERT INTO tx VALUES (1, '2026-12-01', 'Rent', 'Housing / Rent', 'Cash', 'Expense', 115050, 'n');
            INSERT INTO rule VALUES (1, 1, '2027-01-01', 'Rent', 'Housing / Rent', 'Cash', 'Expense', 115050, 'n');
        """)
        old.close()

    def test_amounts_keep_their_value_and_convert_only_once(self):
        for _ in range(3):
            db = data.connect(self.path)
            self.assertEqual(db.execute("SELECT milli FROM tx").fetchall(), [(1150500,)])
            self.assertEqual(db.execute("SELECT milli FROM rule").fetchall(), [(1150500,)])
            db.close()
        self.assertEqual(len(list(self.folder.glob("ledger-before-millimes-*.db"))), 1)

    def test_backup_holds_the_original(self):
        data.connect(self.path).close()
        db = sqlite3.connect(next(self.folder.glob("ledger-before-millimes-*.db")))
        self.assertEqual(db.execute("SELECT cents FROM tx").fetchall(), [(115050,)])
        db.close()


class Repeats(Database):
    def test_catches_up_once_and_recovers_from_short_months(self):
        self.add("2026-01-31", repeat=True)
        today = dt.date(2026, 4, 15)
        self.assertEqual(data.post_due(self.db, today), 2)
        self.assertEqual(self.dates(), ["2026-01-31", "2026-02-28", "2026-03-31"])
        self.assertEqual(data.post_due(self.db, today), 0)

    def test_added_on_the_due_day_not_before(self):
        self.add("2026-11-10", repeat=True)
        self.assertEqual(data.post_due(self.db, dt.date(2026, 12, 9)), 0)
        self.assertEqual(data.post_due(self.db, dt.date(2026, 12, 10)), 1)

    def test_normal_entries_do_not_repeat(self):
        self.add("2026-01-01")
        self.assertEqual(data.post_due(self.db, dt.date(2027, 1, 1)), 0)


class ExportAndReset(Database):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.add("2026-11-30", "100", "Income", description='Café, "bonus"')
        self.add("2026-12-05", "30.5", repeat=True)

    def count(self, db, table):
        return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def test_csv_has_every_row_and_keeps_special_characters(self):
        path = self.folder / "out.csv"
        data.write_csv(path, calc.rows_with_balance(self.db), "TND")
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual({r["Currency"] for r in rows}, {"TND"})
        self.assertEqual([(r["Description"], r["Type"], r["Amount"], r["Balance"]) for r in rows],
                         [('Café, "bonus"', "Income", "100.000", "100.000"),
                          ("Shop", "Expense", "30.500", "69.500")])

    def test_reset_clears_everything_and_backs_it_up(self):
        before = calc.rows_with_balance(self.db)
        backup = self.folder / "backup.db"
        data.reset(self.db, backup)
        self.assertEqual((self.count(self.db, "tx"), self.count(self.db, "rule")), (0, 0))
        saved = data.connect(backup)
        self.addCleanup(saved.close)
        self.assertEqual(calc.rows_with_balance(saved), before)
        self.assertEqual(self.count(saved, "rule"), 1)

    def test_ledger_works_after_reset(self):
        data.reset(self.db, self.folder / "backup.db")
        self.assertEqual(data.post_due(self.db, dt.date(2028, 1, 1)), 0)  # no repeats come back
        self.add("2027-01-02", "5", "Income")
        self.assertEqual(calc.rows_with_balance(self.db)[-1][8], 5)

    def test_nothing_is_erased_if_the_backup_fails(self):
        existing = self.folder / "backup.db"
        existing.write_text("older backup")
        for path in (existing, self.folder / "missing" / "backup.db"):
            with self.subTest(path.name), self.assertRaises(OSError):
                data.reset(self.db, path)
        self.assertEqual((self.count(self.db, "tx"), self.count(self.db, "rule")), (2, 1))
        self.assertEqual(existing.read_text(), "older backup")


if __name__ == "__main__":
    unittest.main()
