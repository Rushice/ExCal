"""Printing the results of commands on the command line."""

from pathlib import Path
from typing import Iterable, List, Literal

from amount import format_money
from category import Category
from expense import Expense
from results import (
    AmountChange,
    BreakdownLine,
    Deposit,
    ExpenseList,
    MonthSalary,
    PiggyBankActivity,
    Summary,
)


def print_warnings(warnings: Iterable[str]) -> None:
    for warning in warnings:
        print(f"Warning: {warning}")


def created_database_message(path: Path) -> str:
    return f"Creating database {path}"


def print_created_database(path: Path) -> None:
    print(created_database_message(path))


def print_upgraded_database(path: Path, backup: Path) -> None:
    print(upgraded_database_message(path, backup))


def upgraded_database_message(path: Path, backup: Path) -> str:
    return f"Upgraded the database {path}. A copy from before the upgrade is at {backup}"


# ── expenses ──────────────────────────────────────────────────────────────────


def added_expense_message(expense: Expense) -> str:
    paid_from = ", paid from the piggy bank" if expense.from_piggy_bank else ""
    return f"✓ Added {format_money(expense.amount)} to {expense.category} on {expense.date}{paid_from}"


def print_added_expense(expense: Expense) -> None:
    print(f"\n{added_expense_message(expense)}")


def edited_expense_message() -> str:
    return "✓ Expense updated"


def print_edited_expense(expense: Expense) -> None:
    print(f"{edited_expense_message()}:")
    _print_expense_line(expense)


def deleted_expense_message() -> str:
    return "✓ Expense deleted successfully!"


def print_deleted_expense() -> None:
    print(deleted_expense_message())


def print_expense_list(expenses: ExpenseList) -> None:
    print_warnings(expenses.warnings)
    if expenses.rows:
        _print_expense_table(expenses)
    elif expenses.filtered:
        print("\nNo matching expenses.")
    else:
        print("\nNo expenses recorded yet.")
    if expenses.deposited:
        print(f"Piggy-banked: {format_money(expenses.deposited)}")


def _print_expense_table(expenses: ExpenseList) -> None:
    print(f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}")
    print("-" * 80)
    for expense in expenses.rows:
        _print_expense_line(expense)
    print("-" * 80)
    print(f"Total Expenses: {format_money(expenses.total)}")
    if expenses.has_piggy_bank_purchases:
        print(f"Budgeted: {format_money(expenses.budgeted_total)}")


def _print_expense_line(expense: Expense) -> None:
    marker = " (paid from piggy bank)" if expense.from_piggy_bank else ""
    print(
        f"{expense.id:<5} {expense.date:<12} {expense.category:<20} "
        f"${expense.amount:<10,.2f} {expense.description}{marker}"
    )


def print_categories(categories: List[Category]) -> None:
    print("Categories:")
    for category in categories:
        print(f"- {category}")


# ── salary and summary ────────────────────────────────────────────────────────


def print_salary(salary: MonthSalary) -> None:
    print(f"\nSalary for {salary.month}: {format_money(salary.amount)}")


def salary_change_message(change: AmountChange) -> str:
    return f"✓ Salary set {_from_to(change)} for {change.month}"


def print_salary_change(change: AmountChange) -> None:
    print(salary_change_message(change))


def print_summary(summary: Summary) -> None:
    print_warnings(summary.warnings)
    if summary.is_empty:
        print(f"\nNo expenses recorded for {summary.label}.")
        return

    print(f"\nSummary for {summary.label}:")
    print(f"Total Expenses: {format_money(summary.total)}")
    print(f"Salary: {format_money(summary.salary)}")
    print(f"Remaining Budget: {format_money(summary.remaining)}")
    _print_breakdown(summary)
    if summary.piggy_bank is not None:
        _print_piggy_bank_activity(summary.piggy_bank)


def _print_breakdown(summary: Summary) -> None:
    if summary.has_goals:
        print(f"\n{'Category':<24} {'Amount':>14} {'% of salary':>14} {'Goal':>7}  Compared with goal")
        print("-" * 82)
    else:
        print(f"\n{'Category':<24} {'Amount':>14} {'% of expenses':>14}")
        print("-" * 54)

    for bracket in summary.brackets:
        text = _breakdown_text(bracket)
        if bracket.goal is not None:
            goal = bracket.goal
            comparison = goal.verdict
            if goal.difference:
                comparison = f"{format_money(goal.difference)} {goal.verdict}"
            text += f" {f'{goal.percent:g}%':>7}  {comparison}"
        print(text)
        for line in bracket.lines:
            print(_breakdown_text(line, indent="  "))


def _breakdown_text(line: BreakdownLine, indent: str = "") -> str:
    return f"{indent + line.name:<24} {format_money(line.amount):>14} {f'{line.share:.1%}':>14}"


def _print_piggy_bank_activity(activity: PiggyBankActivity) -> None:
    print("\nPiggy bank:")
    print(f"Deposited: {format_money(activity.deposited)}")
    print(f"Spent: {format_money(activity.spent)}")
    print(f"Balance: {format_money(activity.balance)}")


# ── subscriptions ─────────────────────────────────────────────────────────────


def print_subscriptions(subscriptions: List[Expense]) -> None:
    if not subscriptions:
        print("No subscriptions yet.")
        return
    print("Subscriptions:")
    for subscription in subscriptions:
        _print_expense_line(subscription)


def subscription_change_message(
    action: Literal["Added", "Updated", "Deleted"], subscription: Expense
) -> str:
    return (
        f"✓ {action} subscription {subscription.description}: {format_money(subscription.amount)} "
        f"in {subscription.category}, starting {subscription.date}"
    )


def print_subscription_change(
    action: Literal["Added", "Updated", "Deleted"], subscription: Expense
) -> None:
    print(subscription_change_message(action, subscription))


# ── piggy bank ────────────────────────────────────────────────────────────────


def print_balance(balance: float) -> None:
    print(f"Piggy bank balance: {format_money(balance)}")


def balance_change_message(change: AmountChange) -> str:
    return f"✓ Piggy bank balance set {_from_to(change)}"


def print_balance_change(change: AmountChange) -> None:
    print(balance_change_message(change))


def deposit_message(deposit: Deposit) -> str:
    if deposit.amount > 0:
        done = f"Deposited {format_money(deposit.amount)} into"
    else:
        done = f"Took {format_money(-deposit.amount)} out of"
    return (
        f"✓ {done} the piggy bank for {deposit.month}. "
        f"Deposited this month: {format_money(deposit.month_total)}"
    )


def print_deposit(deposit: Deposit) -> None:
    print(deposit_message(deposit))


def deposits_change_message(change: AmountChange) -> str:
    return f"✓ Deposits set {_from_to(change)} for {change.month}"


def print_deposits_change(change: AmountChange) -> None:
    print(deposits_change_message(change))


def _from_to(change: AmountChange) -> str:
    return f"from {format_money(change.old)} to {format_money(change.new)}"
