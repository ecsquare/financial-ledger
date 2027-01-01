import unittest

from ledger import calc, data


class Database(unittest.TestCase):
    """Gives each test an empty in-memory data."""

    def setUp(self):
        self.db = data.connect(":memory:")
        self.addCleanup(self.db.close)

    def add(self, date="2026-12-05", amount="10", kind="Expense", tx_id=None, repeat=False, **fields):
        row = {"date": date, "amount": amount, "kind": kind, "description": "Shop",
               "category": "Groceries", "method": "Cash", "notes": ""} | fields
        data.save(self.db, row, tx_id, repeat)

    def dates(self):
        return [r[1] for r in calc.rows_with_balance(self.db)]
