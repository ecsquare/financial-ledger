"""Tests for amounts and currencies. Run: python3 -m unittest -v"""
import unittest
from decimal import Decimal

from ledger.currency import CURRENCIES, DEFAULT_CURRENCY, from_db, money, parse_amount, plain, to_db


class Amounts(unittest.TestCase):
    def test_text_becomes_decimal(self):
        for text, amount in (("42.50", "42.5"), ("1,234.5", "1234.5"), (" 7 ", "7"), ("12.875", "12.875"), ("0.001", "0.001")):
            with self.subTest(text):
                self.assertIsInstance(parse_amount(text), Decimal)
                self.assertEqual(parse_amount(text), Decimal(amount))

    def test_bad_amounts_are_rejected(self):
        for text in ("", "abc", "0", "-5", "0.0001", "NaN", "Infinity"):
            with self.subTest(text), self.assertRaises(ValueError):
                parse_amount(text)

    def test_two_decimal_currencies_round_to_two(self):
        self.assertEqual(parse_amount("12.876", "EUR"), Decimal("12.88"))
        with self.assertRaises(ValueError):
            parse_amount("0.001", "EUR")

    def test_format(self):
        self.assertEqual(money(Decimal("1234.567")), "1,234.567")
        self.assertEqual(money(Decimal("-0.005")), "-0.005")
        self.assertEqual(money(Decimal("1234.56"), "EUR"), "1,234.56")
        self.assertEqual(plain(Decimal("1234.5")), "1234.500")

    def test_file_format_is_exact(self):
        for text in ("0.001", "12.875", "999999999999.999"):
            self.assertEqual(from_db(to_db(Decimal(text))), Decimal(text))

    def test_configuration_fits_the_file_format(self):
        self.assertIn(DEFAULT_CURRENCY, CURRENCIES)
        self.assertTrue(all(0 <= decimals <= 3 for decimals in CURRENCIES.values()))


if __name__ == "__main__":
    unittest.main()
