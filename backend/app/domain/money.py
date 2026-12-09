"""All money is integer kobo. Percentages are integer basis points (1% = 100 bp)."""
from decimal import Decimal, InvalidOperation

CURRENCY = "NGN"


def naira_to_kobo(value) -> int:
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc
    kobo = d * 100
    if kobo != kobo.to_integral_value():
        raise ValueError("Amount cannot have more than 2 decimal places")
    return int(kobo)


def percent_to_bp(value) -> int:
    d = Decimal(str(value)) * 100
    if d != d.to_integral_value():
        raise ValueError("Percentage can have at most 2 decimal places")
    return int(d)


def percent_of(amount_kobo: int, bp: int) -> int:
    """Rounds down so allocations can never exceed the base."""
    return amount_kobo * bp // 10_000


def format_naira(kobo: int) -> str:
    sign = "-" if kobo < 0 else ""
    kobo = abs(kobo)
    naira, rem = divmod(kobo, 100)
    return f"{sign}NGN {naira:,}" + (f".{rem:02d}" if rem else "")
