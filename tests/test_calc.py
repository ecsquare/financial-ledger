"""Tests for the day-based calculations. Run: python3 -m unittest -v"""
import datetime as dt
import unittest
from decimal import Decimal

from ledger import calc
from tests import Database


class Dates(unittest.TestCase):
    def test_add_months_clamps_to_month_length(self):
        for start, n, day, expected in (("2026-01-31", 1, 31, "2026-02-28"),
                                        ("2028-01-31", 1, 31, "2028-02-29"),
                                        ("2026-02-28", 1, 31, "2026-03-31"),
                                        ("2026-12-15", 1, 15, "2027-01-15")):
            with self.subTest(start):
                self.assertEqual(calc.add_months(start, n, day), expected)


class Reports(Database):
    def setUp(self):
        super().setUp()
        self.add("2026-12-05", "30")  # saved out of date order on purpose
        self.add("2026-11-30", "100", "Income", category="Salary")
        self.add("2026-12-01", "10.10", notes="Birthday")

    def test_balance_follows_date_order(self):
        self.assertEqual([r[8] for r in calc.rows_with_balance(self.db)], [100, Decimal("89.9"), Decimal("59.9")])

    def test_balance_today_ignores_later_entries(self):
        for day, amount in ((dt.date(2026, 11, 29), 0), (dt.date(2026, 11, 30), 100),
                           (dt.date(2026, 12, 4), Decimal("89.9")), (dt.date(2026, 12, 5), Decimal("59.9"))):
            with self.subTest(day):
                self.assertEqual(calc.balance_on(self.db, day), amount)

    def test_totals_leave_out_days_still_to_come(self):
        rows = calc.up_to(calc.rows_with_balance(self.db), dt.date(2026, 12, 4))
        self.assertEqual([r[1] for r in rows], ["2026-11-30", "2026-12-01"])
        self.assertEqual(calc.monthly_totals(rows), [("2026-11", 100, 0), ("2026-12", 0, Decimal("10.1"))])

    def test_month_view_keeps_earlier_balance(self):
        self.assertEqual([r[8] for r in calc.rows_with_balance(self.db, "2026-12")], [Decimal("89.9"), Decimal("59.9")])

    def test_search_ignores_case_and_covers_notes_and_category(self):
        self.assertEqual(len(calc.rows_with_balance(self.db, search="BIRTHDAY")), 1)
        self.assertEqual(len(calc.rows_with_balance(self.db, search="groceries")), 2)
        self.assertEqual(calc.rows_with_balance(self.db, search="missing"), [])

    def test_totals_and_months(self):
        self.assertEqual(calc.category_totals(calc.rows_with_balance(self.db)),
                         {("Income", "Salary"): 100, ("Expense", "Groceries"): Decimal("40.1")})
        self.assertEqual(calc.months(self.db), ["2026-12", "2026-11"])

    def test_monthly_totals_fill_empty_months(self):
        self.add("2026-09-10", "5")
        rows = calc.rows_with_balance(self.db)
        self.assertEqual(calc.monthly_totals(rows), [
            ("2026-09", 0, 5), ("2026-10", 0, 0), ("2026-11", 100, 0), ("2026-12", 0, Decimal("40.1"))])

    def test_monthly_totals_stop_at_the_chosen_month(self):
        rows = calc.rows_with_balance(self.db)
        self.assertEqual(calc.monthly_totals(rows, "2026-11"), [("2026-11", 100, 0)])
        self.assertEqual(calc.monthly_totals(rows, "2027-01")[-1], ("2027-01", 0, 0))
        self.assertEqual(calc.monthly_totals(rows, "2026-10"), [])
        self.assertEqual(calc.monthly_totals([]), [])
