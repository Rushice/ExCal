"""Working with months. A month is represented by the datetime of its first day."""

from datetime import datetime
from typing import Iterable, List, Optional

from errors import ExCalError


def parse_month_start(year: Optional[str], month: Optional[str]) -> datetime:
    """Return the chosen month, defaulting to the current year and month."""
    return datetime(parse_year(year), _parse_month(month), 1)


def parse_year(text: Optional[str]) -> int:
    if text is None:
        return datetime.now().year
    try:
        year = int(text)
    except ValueError:
        year = 0
    if not 1000 <= year <= 9999:
        raise ExCalError(f"Invalid year '{text}'. Use YYYY")
    return year


def _parse_month(text: Optional[str]) -> int:
    if text is None:
        return datetime.now().month
    try:
        month = int(text)
    except ValueError:
        month = 0
    if not 1 <= month <= 12:
        raise ExCalError(f"Invalid month '{text}'. Use a number from 1 to 12")
    return month


def month_key(date: datetime) -> str:
    """The month in the form used for saving and messages, such as 2026-03."""
    return date.strftime("%Y-%m")


def months_between(start: datetime, end: datetime) -> List[datetime]:
    first = start.year * 12 + start.month - 1
    last = end.year * 12 + end.month - 1
    return [datetime(n // 12, n % 12 + 1, 1) for n in range(first, last + 1)]


def saved_months_between(start: datetime, end: datetime, saved: Iterable[datetime]) -> List[datetime]:
    """
    The saved months from start to end, in order.

    A month that isn't saved is skipped: nothing is tracked there, not even its
    subscriptions, until something is saved in it.
    """
    first = datetime(start.year, start.month, 1)
    return sorted(m for m in saved if first <= m <= end)


def format_months(months: List[datetime]) -> str:
    """Format months in order, joining consecutive ones into ranges."""
    runs: List[List[datetime]] = []
    for month in months:
        if runs and len(months_between(runs[-1][-1], month)) == 2:
            runs[-1].append(month)
        else:
            runs.append([month])
    return ", ".join(
        month_key(run[0]) if len(run) == 1 else f"{month_key(run[0])} to {month_key(run[-1])}"
        for run in runs
    )
