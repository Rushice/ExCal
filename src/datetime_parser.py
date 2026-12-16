from datetime import datetime

from errors import ExCalError


def parse_datetime(text: str) -> datetime:
    """
    Parse a date typed by the user, raising ExCalError if it is invalid.

    The parts can be separated by -, /, . or spaces:
        2024-12-25   year, month and day
        12-25        month and day, in the current year
        25           day, in the current month
    """
    normalised = text.strip()
    for delimiter in "/. ":
        normalised = normalised.replace(delimiter, "-")

    now = datetime.now()
    try:
        match [int(part) for part in normalised.split("-")]:
            case [day]:
                return datetime(now.year, now.month, day)
            case [month, day]:
                return datetime(now.year, month, day)
            # Shorter years are ambiguous: 16/12/26 could be 2016 or 2026
            case [year, month, day] if 1000 <= year <= 9999:
                return datetime(year, month, day)
    except (ValueError, OverflowError):
        pass
    raise ExCalError(f"Invalid date '{text}'. Use YYYY-MM-DD, MM-DD or DD")
