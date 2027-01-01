"""Currency settings, and turning amounts into text and back. All money is Decimal."""
from decimal import Decimal, InvalidOperation

# ---- configuration ----
DEFAULT_CURRENCY = "TND"  # for new ledgers; fixed once a ledger has entries
CURRENCIES = {  # code: decimals, three at most (see to_db)
    "TND": 3, "DZD": 2, "LYD": 3, "MAD": 2, "KWD": 3, "JOD": 3, "BHD": 3,
    "EUR": 2, "USD": 2, "GBP": 2, "CHF": 2, "CAD": 2,
}


def parse_amount(text, currency=DEFAULT_CURRENCY):
    """'1,234.5' -> Decimal('1234.500'). Raises ValueError on bad or non-positive input."""
    try:
        amount = Decimal(text.replace(",", "").strip())
        if not amount.is_finite():  # Decimal accepts "NaN" and "Infinity"
            raise InvalidOperation
        amount = amount.quantize(Decimal(1).scaleb(-CURRENCIES[currency]))
    except InvalidOperation:
        raise ValueError("Amount must be a number, e.g. 42.50")
    if amount <= 0:  # checked after rounding, so tiny amounts are rejected too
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
