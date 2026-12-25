import argparse
import io
import sys
from typing import Optional

import printing
from category_manager import CategoryManager
from config import Config
from errors import ExCalError
from expense_tracker import SORT_KEYS, ExpenseTracker
from interactive_mode import interactive_mode
from store import Store
from subscriptions_manager import SubscriptionsManager


def init_parsers(repl: bool = False) -> argparse.ArgumentParser:
    """Build the parser for the command line, or for lines typed in interactive mode."""
    parser = argparse.ArgumentParser(
        prog="" if repl else None,
        description="Expense Tracker CLI - Manage your personal expenses",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s add 45.50 Food "Lunch"                # Add expense, dated today
  %(prog)s view                                  # View this month's expenses
  %(prog)s view -y 2026                          # View a whole year
  %(prog)s view -c Food -s amount -r             # View Food, largest first
  %(prog)s summary -m 3                          # Summary for March
  %(prog)s edit 5 -a 12.50                       # Correct the amount of expense 5
  %(prog)s delete 5                              # Delete expense 5
  %(prog)s salary -a 4000                        # Set this month's salary
  %(prog)s subscriptions add 98 Others "Gym" 2026-07-05
  %(prog)s piggybank deposit 500                 # Deposit into the piggy bank
  %(prog)s add 2500 Travel "Flights" --from-piggybank  # Pay from the piggy bank
  %(prog)s piggybank set 2000                    # Overwrite the piggy bank balance
        """,
    )

    # Interactive mode
    if not repl:
        parser.add_argument(
            "-i", "--interactive", action="store_true",
            help="Start a prompt for typing commands one after another (the default with no command)",
        )

    # Actions
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Add
    add_parser = subparsers.add_parser("add", help="Add a new expense")
    add_parser.add_argument("amount", type=float)
    add_parser.add_argument("category", type=str)
    add_parser.add_argument("description", type=str)
    add_parser.add_argument("-d", "--date", type=str, help="YYYY-MM-DD, default: today")
    add_parser.add_argument(
        "--from-piggybank", action="store_true",
        help="Pay from the piggy bank balance instead of the month's budget",
    )

    # Edit
    edit_parser = subparsers.add_parser(
        "edit", help="Edit an expense",
        description="Edit an expense. Give at least one option; anything left out stays the same.",
    )
    edit_parser.add_argument("id", type=int, help="ID to edit")
    edit_parser.add_argument("-a", "--amount", type=float, help="New amount")
    edit_parser.add_argument("-c", "--category", type=str, help="New category")
    edit_parser.add_argument("--description", type=str, help="New description")
    edit_parser.add_argument("-d", "--date", type=str, help="New date (YYYY-MM-DD)")

    # Delete
    delete_parser = subparsers.add_parser("delete", help="Delete an expense")
    delete_parser.add_argument("id", type=int, help="ID to delete")

    # View (Show expenses)
    view_parser = subparsers.add_parser("view", help="View, filter and sort expenses")
    view_parser.add_argument("-y", "--year", type=str, help="YYYY for year; without -m, covers the whole year")
    view_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")
    view_parser.add_argument("-c", "--category", action="append", help="Only show this category; repeat for more than one")
    view_parser.add_argument("--from", dest="from_date", metavar="DATE", help="Only show expenses from this date (YYYY-MM-DD)")
    view_parser.add_argument("--to", dest="to_date", metavar="DATE", help="Only show expenses up to this date (needs --from)")
    view_parser.add_argument("-s", "--sort", choices=list(SORT_KEYS), help="Sort by this column, lowest or earliest first")
    view_parser.add_argument("-r", "--reverse", action="store_true", help="Reverse the order")

    # List Categories
    subparsers.add_parser("categories", help="View all categories")

    # Salary
    salary_parser = subparsers.add_parser("salary", help="Set or view salary")
    salary_parser.add_argument("-a", "--amount", type=float, help="Set salary amount")
    salary_parser.add_argument("-y", "--year", type=str, help="YYYY for year, default: current year")
    salary_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")

    # Summary (Shows expenditure summary for a given month or year)
    summary_parser = subparsers.add_parser("summary", help="View summary of expenses")
    summary_parser.add_argument("-y", "--year", type=str, help="YYYY for year; without -m, covers the whole year")
    summary_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")

    # Subscription Expenses
    subscription_parser = subparsers.add_parser("subscriptions", help="Subscription Expenses")
    subscription_subparser = subscription_parser.add_subparsers(dest="subscriptions_command", help="Subscriptions commands")
    # Add Subscription
    subscription_add_parser = subscription_subparser.add_parser("add", help="Add a subscription expense")
    subscription_add_parser.add_argument("amount", type=float, help="Subscription amount")
    subscription_add_parser.add_argument("category", type=str, help="Subscription category")
    subscription_add_parser.add_argument("description", type=str, help="Subscription description")
    subscription_add_parser.add_argument("date", type=str, help="Subscription start date (YYYY-MM-DD)")

    # List Subscriptions
    subscription_subparser.add_parser("list", help="List all subscription expenses (the default)")

    # Update Subscription
    subscription_update_parser = subscription_subparser.add_parser("update", help="Update a subscription expense")
    subscription_update_parser.add_argument("id", type=int, help="ID of the subscription to update")
    subscription_update_parser.add_argument("amount", type=float, help="New subscription amount")
    subscription_update_parser.add_argument("category", type=str, help="New subscription category")
    subscription_update_parser.add_argument("description", type=str, help="New subscription description")
    subscription_update_parser.add_argument("date", type=str, help="New subscription start date (YYYY-MM-DD)")

    # Delete Subscription
    subscription_delete_parser = subscription_subparser.add_parser("delete", help="Delete a subscription expense")
    subscription_delete_parser.add_argument("id", type=int, help="ID of the subscription to delete")

    # Piggy bank
    piggybank_parser = subparsers.add_parser(
        "piggybank", help="Deposit into the piggy bank, or view or set its balance",
        description="Deposit into the piggy bank, or show or overwrite its balance. "
        "Each month keeps a running total of what was deposited.",
    )
    piggybank_subparser = piggybank_parser.add_subparsers(dest="piggybank_command", help="Piggy bank commands")
    piggybank_subparser.add_parser("show", help="Show the balance (the default)")
    piggybank_set_parser = piggybank_subparser.add_parser("set", help="Overwrite the balance")
    piggybank_set_parser.add_argument("amount", type=float, help="New balance, 0 or more")
    piggybank_deposit_parser = piggybank_subparser.add_parser(
        "deposit", help="Add to a month's deposits and the balance",
        description="Add to a month's deposits and the balance. "
        "A negative amount takes a mistaken deposit back out.",
    )
    piggybank_deposit_parser.add_argument("amount", type=float, help="Amount to deposit; negative to take some back out")
    piggybank_deposit_parser.add_argument("-y", "--year", type=str, help="YYYY for year, default: current year")
    piggybank_deposit_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")
    piggybank_deposits_parser = piggybank_subparser.add_parser("deposits", help="Correct a month's deposits")
    piggybank_deposits_subparser = piggybank_deposits_parser.add_subparsers(
        dest="deposits_command", required=True, help="Deposits commands",
    )
    deposits_set_parser = piggybank_deposits_subparser.add_parser(
        "set", help="Overwrite a month's deposits",
        description="Overwrite a month's deposits, moving the balance by the difference.",
    )
    deposits_set_parser.add_argument("amount", type=float, help="New total for the month, 0 or more")
    deposits_set_parser.add_argument("-y", "--year", type=str, help="YYYY for year, default: current year")
    deposits_set_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")

    return parser


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """
    Run one parsed command and print its result.

    The config is loaded and the database opened each time, so that commands in
    interactive mode see changes to the config, and leave the database closed.
    """
    config = Config()
    with Store(config.database) as store:
        if store.created:
            printing.print_created_database(store.path)
        if store.backup is not None:
            printing.print_upgraded_database(store.path, store.backup)
        category_manager = CategoryManager(config)
        subscription_manager = SubscriptionsManager(store, category_manager)
        tracker = ExpenseTracker(config, store, subscription_manager, category_manager)

        try:
            _run_command(args, parser, tracker)
        except ExCalError as e:
            printing.print_warnings(e.warnings)
            raise


def _run_command(
    args: argparse.Namespace, parser: argparse.ArgumentParser, tracker: ExpenseTracker
) -> None:
    match args.command:
        case "add":
            printing.print_added_expense(tracker.add_expense(
                args.amount, args.category, args.description, args.date,
                args.from_piggybank,
            ))
        case "edit":
            printing.print_edited_expense(tracker.edit_expense(
                args.id, args.amount, args.category, args.description, args.date
            ))
        case "delete":
            tracker.delete_expense(args.id)
            printing.print_deleted_expense()
        case "view":
            printing.print_expense_list(tracker.view_all_expenses(
                args.year, args.month, args.category,
                args.from_date, args.to_date, args.sort, args.reverse,
            ))
        case "categories":
            printing.print_categories(tracker.category_manager.categories)
        case "salary":
            if args.amount is not None:
                printing.print_salary_change(tracker.set_salary(args.amount, args.year, args.month))
            else:
                printing.print_salary(tracker.view_salary(args.year, args.month))
        case "summary":
            printing.print_summary(tracker.view_summary(args.year, args.month))
        case "subscriptions":
            _run_subscriptions_command(args, tracker.subscriptions_manager)
        case "piggybank":
            _run_piggybank_command(args, tracker)
        case _:
            parser.print_help()


def _run_subscriptions_command(args: argparse.Namespace, manager: SubscriptionsManager) -> None:
    match args.subscriptions_command:
        case "add":
            added = manager.add_subscription(
                args.amount, args.category, args.description, args.date
            )
            printing.print_subscription_change("Added", added)
        case "list" | None:
            printing.print_subscriptions(manager.subscriptions)
        case "update":
            updated = manager.update_subscription(
                args.id, args.amount, args.category, args.description, args.date
            )
            printing.print_subscription_change("Updated", updated)
        case "delete":
            printing.print_subscription_change("Deleted", manager.delete_subscription(args.id))


def _run_piggybank_command(args: argparse.Namespace, tracker: ExpenseTracker) -> None:
    match args.piggybank_command:
        case "show" | None:
            printing.print_balance(tracker.piggy_bank.balance)
        case "set":
            printing.print_balance_change(tracker.piggy_bank.set_balance(args.amount))
        case "deposit":
            printing.print_deposit(tracker.deposit(args.amount, args.year, args.month))
        case "deposits":
            printing.print_deposits_change(tracker.set_deposits(args.amount, args.year, args.month))


def main(argv: Optional[list[str]] = None) -> None:
    parser = init_parsers()
    args = parser.parse_args(argv)

    if args.interactive or args.command is None:
        Config()  # Report a broken config before showing the prompt
        repl_parser = init_parsers(repl=True)
        interactive_mode(repl_parser, lambda line_args: run_command(line_args, repl_parser))
    else:
        run_command(args, parser)


def allow_any_output() -> None:
    """Show '?' for characters the output can't encode, instead of crashing after a save."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


if __name__ == "__main__":
    allow_any_output()
    try:
        main()
    except ExCalError as e:
        sys.exit(f"Error: {e}")
