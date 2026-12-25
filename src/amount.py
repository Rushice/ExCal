import math

from errors import ExCalError


def format_money(amount: float) -> str:
    return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"


def parse_amount(text: str) -> float:
    """Parse an amount typed in a form. It still has to be validated."""
    try:
        return float(text)
    except ValueError:
        raise ExCalError(f"Invalid amount '{text}'. Use a number, such as 12.50") from None


def validate_amount(amount: float, allow_zero: bool = False) -> float:
    """Return the amount rounded to cents, or raise ExCalError if it is unusable."""
    if not math.isfinite(amount):
        raise ExCalError("Amount must be a finite number")

    rounded = round(amount, 2)
    if amount < 0 or (rounded == 0 and not allow_zero):
        limit = "0 or more" if allow_zero else "at least 0.01"
        raise ExCalError(f"Amount must be {limit}")
    return rounded
