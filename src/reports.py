"""Working out expense lists, summaries and the warnings that go with them."""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from category import CONFIGURABLE_BRACKETS, BudgetBracket
from category_manager import CategoryManager
from expense import Expense
from periods import format_months
from results import (
    BracketBreakdown,
    BreakdownLine,
    GoalComparison,
    PiggyBankActivity,
    Summary,
    Verdict,
)


@dataclass
class ReportPeriod:
    """The saved months a report covers, and warnings about those it skips."""

    label: str
    months: List[datetime]
    warnings: List[str]
    # Dates as YYYY-MM-DD if a range was asked for. A range can have no last date
    first: Optional[str] = None
    last: Optional[str] = None


def missing_month_warnings(missing: List[datetime]) -> List[str]:
    """Warn about months in a report that aren't saved: nothing is tracked there."""
    now = datetime.now()
    started = [m for m in missing if m <= now]
    future = [m for m in missing if m > now]
    warnings = []
    if started:
        warnings.append(f"No saved data for {format_months(started)}. Skipped because nothing is tracked there.")
    if future:
        warnings.append(f"No saved data for {format_months(future)}. Skipped because it is in the future.")
    return warnings


def missing_salary_warning(months: List[datetime]) -> str:
    return (
        f"No salary set for {format_months(months)}. "
        "Goals and remaining budget will look worse than they are."
    )


def summarise(
    period: ReportPeriod,
    expenses: List[Expense],
    salary: float,
    deposited: float,
    goals: Dict[BudgetBracket, float],
    category_manager: CategoryManager,
    piggy_bank_balance: float,
) -> Summary:
    budgeted = [e for e in expenses if e.is_budgeted]
    total = sum(e.amount for e in budgeted)
    salary_after_deposits = salary - deposited
    remaining = salary_after_deposits - total
    has_goals = salary_after_deposits > 0

    brackets = []
    for bracket, totals in _totals_by_bracket(budgeted, category_manager).items():
        amounts = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
        if has_goals:
            if bracket == BudgetBracket.SAVINGS:
                amounts.append(("Remaining budget", remaining))  # It counts as savings
            brackets.append(_break_down(bracket, amounts, salary_after_deposits, goals))
        else:
            brackets.append(_break_down(bracket, amounts, total, {}))

    spent = sum(e.amount for e in expenses if e.from_piggy_bank)
    piggy_bank = None
    if deposited or spent or piggy_bank_balance:
        piggy_bank = PiggyBankActivity(deposited, spent, piggy_bank_balance)
    return Summary(
        label=period.label,
        total=total,
        salary=salary,
        remaining=remaining,
        has_goals=has_goals,
        brackets=brackets,
        piggy_bank=piggy_bank,
        warnings=period.warnings,
    )


def _totals_by_bracket(
    expenses: List[Expense], category_manager: CategoryManager
) -> Dict[str, Dict[str, float]]:
    """Return the total of each category, grouped by budget bracket."""
    # Include every bracket with a goal, so that an empty one is visible
    brackets: Dict[str, Dict[str, float]] = {bracket: {} for bracket in CONFIGURABLE_BRACKETS}
    for expense in expenses:
        category = category_manager.get_category(expense.category)
        bracket = category.budget_bracket if category else "not in config"
        totals = brackets.setdefault(bracket, {})
        totals[expense.category] = totals.get(expense.category, 0) + expense.amount
    return brackets


def _break_down(
    bracket: str,
    amounts: List[Tuple[str, float]],
    base: float,
    goals: Dict[BudgetBracket, float],
) -> BracketBreakdown:
    """Work out a bracket and its categories as shares of the base amount."""

    def share(amount: float) -> float:
        return amount / base if base else 0

    total = sum(amount for _, amount in amounts)
    goal = None
    if bracket in goals:
        goal = _compare_with_goal(bracket, total, goals[bracket], base)
    lines = [BreakdownLine(name, amount, share(amount)) for name, amount in amounts]
    return BracketBreakdown(bracket.capitalize(), total, share(total), lines, goal)


def _compare_with_goal(bracket: str, amount: float, percent: float, base: float) -> GoalComparison:
    """Needs and wants are limits to stay under, while savings is a target to reach."""
    difference = round(amount - base * percent / 100, 2)
    if difference == 0:
        verdict = Verdict.ON_TARGET
    elif bracket == BudgetBracket.SAVINGS:
        verdict = Verdict.ABOVE if difference > 0 else Verdict.SHORT
    else:
        verdict = Verdict.OVER if difference > 0 else Verdict.LEFT
    return GoalComparison(percent, abs(difference), verdict)
