"""Currency settings, and turning amounts into text and back. All money is Decimal."""
import re
from decimal import Decimal

# ---- configuration ----
DEFAULT_CURRENCY = "TND"  # for new ledgers; fixed once a ledger has entries
CURRENCIES = {  # code: decimals, three at most (see to_db)
    "TND": 3, "DZD": 2, "LYD": 3, "MAD": 2, "KWD": 3, "JOD": 3, "BHD": 3,
    "EUR": 2, "USD": 2, "GBP": 2, "CHF": 2, "CAD": 2,
}


def is_amount_so_far(text, currency=DEFAULT_CURRENCY):
    """Whether text could be an amount being typed: digits, one point, no extra decimals."""
    return re.fullmatch(rf"[0-9]{{0,12}}(\.[0-9]{{0,{CURRENCIES[currency]}}})?", text) is not None


def parse_amount(text, currency=DEFAULT_CURRENCY):
    """'1234.5' -> Decimal('1234.5'). Raises ValueError unless it's a plain number above zero."""
    text = text.strip()
    if not is_amount_so_far(text, currency) or not text.strip("."):
        raise ValueError(f"Amount must be a number with up to {CURRENCIES[currency]} decimals, e.g. 42.50")
    amount = Decimal(text)
    if amount <= 0:
        raise ValueError("Amount must be greater than zero")
    return amount


def plain(amount, currency=DEFAULT_CURRENCY):
    """Just the number, for editing and CSV: '1234.500'."""
    return f"{amount:.{CURRENCIES[currency]}f}"


def money(amount, currency=DEFAULT_CURRENCY):
    """For reading: '1,234.500'. The currency itself is shown once, at the top of the window."""
    return f"{amount:,.{CURRENCIES[currency]}f}"


# SQLite has no decimal type, so the file holds whole thousandths, which are exact.

def to_db(amount):
    return int(amount * 1000)


def from_db(milli):
    return Decimal(milli) / 1000
