"""What commands return, for the command line or another front end to show."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import List, Optional

from expense import Expense
from periods import Period


@dataclass
class AmountChange:
    """An amount that was overwritten, and the month it belongs to if it has one."""

    old: float
    new: float
    month: Optional[str] = None


@dataclass
class MonthSalary:
    month: str
    amount: float


@dataclass
class Deposit:
    """Money put into the piggy bank, or taken back out if the amount is negative."""

    month: str
    amount: float
    # The month's deposits so far, including this one
    month_total: float


@dataclass
class ExpenseList:
    """Expenses chosen by period, category or date, in the order asked for."""

    rows: List[Expense]
    # Whether a category or date range left some expenses out
    filtered: bool
    # Deposits in the period. Always 0 if filtered, as they have no date or category
    deposited: float
    warnings: List[str]

    @property
    def total(self) -> float:
        return sum(e.amount for e in self.rows)

    @property
    def budgeted_total(self) -> float:
        """The part of the total that counts against the budget, as in the summary."""
        return sum(e.amount for e in self.rows if e.is_budgeted)

    @property
    def has_piggy_bank_purchases(self) -> bool:
        return any(e.from_piggy_bank for e in self.rows)


@dataclass
class MonthView:
    """Everything the web app shows for one month. Months are given as YYYY-MM."""

    month: str
    # The months beside it, or None if ExCal can't use them
    previous: Optional[str]
    next: Optional[str]
    is_saved: bool
    expenses: ExpenseList
    salary: float
    # What saving something in the month would add to it. Empty if it is already saved
    coming_subscriptions: List[Expense]
    # The categories to filter by, and those of them that were asked for
    category_choices: List[str]
    chosen_categories: List[str]


@dataclass
class PiggyBankView:
    """The balance now, and what one month has deposited so far. Months are given as YYYY-MM."""

    month: str
    # The months beside it, or None if ExCal can't use them
    previous: Optional[str]
    next: Optional[str]
    balance: float
    deposited: float


@dataclass
class BreakdownLine:
    name: str
    amount: float
    # Of salary after deposits, or of the expenses if there is none left. 1 is all of it
    share: float


class Verdict(StrEnum):
    """How an amount compares with its goal."""

    ON_TARGET = "on target"
    # Needs and wants, which are limits to stay under
    LEFT = "left"
    OVER = "over"
    # Savings, which is a target to reach
    SHORT = "short"
    ABOVE = "above"


@dataclass
class GoalComparison:
    percent: float
    # How far the amount is from the goal, never negative
    difference: float
    verdict: Verdict


@dataclass
class BracketBreakdown(BreakdownLine):
    """A budget bracket's total, with its categories from largest to smallest."""

    lines: List[BreakdownLine]
    goal: Optional[GoalComparison] = None


@dataclass
class PiggyBankActivity:
    """The period's deposits and purchases, and the balance now."""

    deposited: float
    spent: float
    balance: float


@dataclass
class Summary:
    """
    A period's totals, and its breakdown by budget bracket.

    Deposits come out of salary first, so goals apply to what's left, and piggy bank
    purchases were paid for by earlier deposits, so they are left out.
    """

    label: str
    total: float = 0
    salary: float = 0
    remaining: float = 0
    # Whether brackets are compared with salary and goals, or only with the expenses
    has_goals: bool = False
    # Empty if nothing is recorded in the period
    brackets: List[BracketBreakdown] = field(default_factory=list)
    # None if the piggy bank is unused
    piggy_bank: Optional[PiggyBankActivity] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.brackets


@dataclass
class SummaryView:
    """A summary, and where to go from it."""

    period: Period
    # The months or years beside it as YYYY-MM or YYYY, or None if ExCal can't use them
    previous: Optional[str]
    next: Optional[str]
    summary: Summary
