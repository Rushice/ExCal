"""Printing expenses, summaries and the warnings that go with them."""

from datetime import datetime
from typing import Dict, List, Tuple

from category import CONFIGURABLE_BRACKETS, BudgetBracket
from category_manager import CategoryManager
from expense import Expense
from periods import format_months


def format_money(amount: float) -> str:
    return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"


def print_expenses(rows: List[Tuple[int, Expense]]) -> None:
    """
    Print a table of expenses with their IDs, and their total.

    If any are deposits or piggy bank purchases, also print the part of the total
    that counts against the budget, as the summary does.
    """
    print(f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}")
    print("-" * 80)
    for expense_id, expense in rows:
        expense.print_expense_line(expense_id)
    print("-" * 80)
    expenses = [e for _, e in rows]
    print(f"Total Expenses: {format_money(sum(e.amount for e in expenses))}")
    budgeted = [e for e in expenses if e.is_budgeted]
    if len(budgeted) < len(expenses):
        print(f"Budgeted: {format_money(sum(e.amount for e in budgeted))}")


def warn_missing_months(missing: List[datetime]) -> None:
    """Warn about months in a report that have no file: nothing is tracked there."""
    now = datetime.now()
    started = [m for m in missing if m <= now]
    future = [m for m in missing if m > now]
    if started:
        print(f"Warning: No saved data for {format_months(started)}. Skipped because nothing is tracked there.")
    if future:
        print(f"Warning: No saved data for {format_months(future)}. Skipped because it is in the future.")


def warn_missing_salaries(months: List[datetime]) -> None:
    print(
        f"Warning: No salary set for {format_months(months)}. "
        "Goals and remaining budget will look worse than they are."
    )


def print_summary(
    label: str,
    expenses: List[Expense],
    salary: float,
    goals: Dict[BudgetBracket, float],
    category_manager: CategoryManager,
    piggy_bank_balance: float,
) -> None:
    """
    Print the totals, the breakdown by budget bracket and the piggy bank.

    Deposits come out of salary first, so goals apply to what's left, and piggy bank
    purchases were paid for by earlier deposits, so they are left out.
    """
    deposited = sum(e.amount for e in expenses if e.is_deposit)
    budgeted = [e for e in expenses if e.is_budgeted]
    total = sum(e.amount for e in budgeted)
    salary_after_deposits = salary - deposited
    remaining = salary_after_deposits - total
    print(f"\nSummary for {label}:")
    print(f"Total Expenses: {format_money(total)}")
    print(f"Salary: {format_money(salary)}")
    print(f"Remaining Budget: {format_money(remaining)}")

    brackets = _totals_by_bracket(budgeted, category_manager)
    if salary_after_deposits > 0:
        _print_goal_breakdown(brackets, salary_after_deposits, remaining, goals)
    else:
        _print_expense_breakdown(brackets, total)

    spent = sum(e.amount for e in expenses if e.from_piggy_bank)
    _print_piggy_bank(deposited, spent, piggy_bank_balance)


def _print_piggy_bank(deposited: float, spent: float, balance: float) -> None:
    """Print the period's deposits and purchases, unless the piggy bank is unused."""
    if not (deposited or spent or balance):
        return
    print("\nPiggy bank:")
    print(f"Deposited: {format_money(deposited)}")
    print(f"Spent: {format_money(spent)}")
    print(f"Balance: {format_money(balance)}")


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


def _print_expense_breakdown(brackets: Dict[str, Dict[str, float]], total: float) -> None:
    """Print each bracket and category as a share of the expenses."""
    print(f"\n{'Category':<24} {'Amount':>14} {'% of expenses':>14}")
    print("-" * 54)
    for bracket, totals in brackets.items():
        print(_breakdown_line(bracket.capitalize(), sum(totals.values()), total))
        _print_categories(_largest_first(totals), total)


def _print_goal_breakdown(
    brackets: Dict[str, Dict[str, float]],
    salary_after_deposits: float,
    remaining: float,
    goals: Dict[BudgetBracket, float],
) -> None:
    """
    Print each bracket and category as a share of salary after deposits, and compare
    brackets with goals.

    The remaining budget counts as savings.
    """
    print(f"\n{'Category':<24} {'Amount':>14} {'% of salary':>14} {'Goal':>7}  Compared with goal")
    print("-" * 82)
    for bracket, totals in brackets.items():
        rows = _largest_first(totals)
        if bracket == BudgetBracket.SAVINGS:
            rows.append(("Remaining budget", remaining))

        bracket_total = sum(amount for _, amount in rows)
        line = _breakdown_line(bracket.capitalize(), bracket_total, salary_after_deposits)
        if bracket in goals:
            goal = goals[bracket]
            goal_amount = salary_after_deposits * goal / 100
            comparison = _compare_with_goal(bracket, bracket_total, goal_amount)
            line += f" {f'{goal:g}%':>7}  {comparison}"
        print(line)
        _print_categories(rows, salary_after_deposits)


def _largest_first(totals: Dict[str, float]) -> List[Tuple[str, float]]:
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))


def _print_categories(rows: List[Tuple[str, float]], base: float) -> None:
    for name, amount in rows:
        print(_breakdown_line(f"  {name}", amount, base))


def _breakdown_line(name: str, amount: float, base: float) -> str:
    share = amount / base if base else 0
    return f"{name:<24} {format_money(amount):>14} {f'{share:.1%}':>14}"


def _compare_with_goal(bracket: BudgetBracket, amount: float, goal: float) -> str:
    """Needs and wants are limits to stay under, while savings is a target to reach."""
    difference = round(amount - goal, 2)
    if difference == 0:
        return "on target"
    if bracket == BudgetBracket.SAVINGS:
        word = "above" if difference > 0 else "short"
    else:
        word = "over" if difference > 0 else "left"
    return f"{format_money(abs(difference))} {word}"
