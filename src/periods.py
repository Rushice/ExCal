"""Working with months and years. A month is represented by the datetime of its first day."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional

from errors import ExCalError

# The years that ExCal can use, which are those that have exactly four digits
YEARS = range(1000, 10000)


def parse_month_start(year: Optional[str], month: Optional[str]) -> datetime:
    """Return the chosen month, defaulting to the current year and month."""
    return datetime(parse_year(year), _parse_month(month), 1)


def parse_month_key(text: Optional[str]) -> datetime:
    """Return the month given as YYYY-MM, defaulting to the current one."""
    if text is None:
        return parse_month_start(None, None)
    match = re.fullmatch(r"([0-9]{4})-(0[1-9]|1[0-2])", text)
    if not match or int(match[1]) not in YEARS:
        raise ExCalError(f"Invalid month '{text}'. Use YYYY-MM")
    return datetime(int(match[1]), int(match[2]), 1)


def parse_year_key(text: str) -> int:
    """Return the year given as exactly YYYY."""
    if not re.fullmatch(r"[0-9]{4}", text):
        raise ExCalError(f"Invalid year '{text}'. Use YYYY")
    return parse_year(text)


def parse_year(text: Optional[str]) -> int:
    if text is None:
        return datetime.now().year
    try:
        year = int(text)
    except ValueError:
        year = 0
    if year not in YEARS:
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


def shift_month(month: datetime, by: int) -> Optional[datetime]:
    """The month that many months later, or None if ExCal can't use its year."""
    year, index = divmod(month.year * 12 + month.month - 1 + by, 12)
    return datetime(year, index + 1, 1) if year in YEARS else None


@dataclass(frozen=True)
class Period:
    """One month, or a whole year if there is no month."""

    year: int
    month: Optional[int] = None

    @property
    def key(self) -> str:
        """The period as YYYY-MM or YYYY, which parse_period_key reads."""
        return str(self.year) if self.month is None else f"{self.year}-{self.month:02d}"

    def shift(self, by: int) -> Optional["Period"]:
        """The period that many months or years later, or None if ExCal can't use its year."""
        if self.month is None:
            return Period(self.year + by) if self.year + by in YEARS else None
        month = shift_month(datetime(self.year, self.month, 1), by)
        return month and Period(month.year, month.month)


def parse_period_key(text: Optional[str]) -> Period:
    """Return the period given as YYYY-MM or YYYY, defaulting to the current month."""
    if text is None or "-" in text:
        month = parse_month_key(text)
        return Period(month.year, month.month)
    return Period(parse_year_key(text))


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
