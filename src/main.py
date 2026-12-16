import argparse
import sys

from category_manager import CategoryManager
import category_manager
from config import Config
from errors import ExCalError
from expense_tracker import SORT_KEYS, ExpenseTracker
from subscriptions_manager import SubscriptionsManager
from interactive_mode import interactive_mode

def init_parsers() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
    description="Expense Tracker CLI - Manage your personal expenses",
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
Examples:
  %(prog)s add 45.50 Food "Lunch"                # Add expense, dated today
  %(prog)s view                                  # View this month's expenses
  %(prog)s view -y 2026                          # View a whole year
  %(prog)s view -c Food -s amount -r             # View Food, largest first
  %(prog)s summary -m 3                          # Summary for March
  %(prog)s delete 5                              # Delete this month's expense 5
  %(prog)s salary -a 4000                        # Set this month's salary
  %(prog)s subscriptions add 98 Others "Gym" 2026-07-05
        """,
    )

    # Interactive mode
    parser.add_argument(
        "-i", "--interactive", action="store_true", help="Run in interactive mode (not working yet)"
    )

    # Actions
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Add
    add_parser = subparsers.add_parser("add", help="Add a new expense")
    add_parser.add_argument("amount", type=float)
    add_parser.add_argument("category", type=str)
    add_parser.add_argument("description", type=str)
    add_parser.add_argument("-d", "--date", type=str, help="YYYY-MM-DD, default: today")

    # Delete
    delete_parser = subparsers.add_parser("delete", help="Delete an expense")
    delete_parser.add_argument("id", type=int, help="ID to delete")
    delete_parser.add_argument("-y", "--year", type=str, help="YYYY for year (needs -m), default: current year")
    delete_parser.add_argument("-m", "--month", type=str, help="MM for month, default: current month")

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
    view_category_parser = subparsers.add_parser("categories", help="View all categories")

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
    subscription_list_parser = subscription_subparser.add_parser("list", help="List all subscription expenses")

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


    # # Category
    # category_parser = subparsers.add_parser("category", help="Category Operations")
    # category_subparser = category_parser.add_subparsers("category_command")

    # # Add
    # category_add_parser = category_subparser.add_parser("add", help = "Add a category")
    # category_add_parser.add_argument("name")
    # category_add_parser.add_argument("budget_bracket")
    
    return parser

def main():
    parser = init_parsers()

    args = parser.parse_args()
    config = Config()
    category_manager = CategoryManager(config)
    subscription_manager = SubscriptionsManager(config, category_manager)
    tracker = ExpenseTracker(config, subscription_manager, category_manager)

    if args.interactive:
        interactive_mode(tracker)

    else:
        match args.command:
            case "add":
                tracker.add_expense(
                    args.amount, args.category, args.description, args.date
                )
            case "delete":
                tracker.delete_expense(args.id, args.year, args.month)
            case "view":
                tracker.view_all_expenses(
                    args.year, args.month, args.category,
                    args.from_date, args.to_date, args.sort, args.reverse,
                )
            case "categories":
                category_manager.print_categories()
            case "salary":
                if args.amount is not None:
                    tracker.set_salary(args.amount, args.year, args.month)
                else:
                    tracker.view_salary(args.year, args.month)
            case "summary":
                tracker.view_summary(args.year, args.month)
            case "subscriptions":
                match args.subscriptions_command:
                    case "add":
                        subscription_manager.add_subscription(
                            args.amount, args.category, args.description, args.date
                        )
                    case "list":
                        subscription_manager.list_subscriptions()
                    case "update":
                        subscription_manager.update_subscription(
                            args.id, args.amount, args.category, args.description, args.date
                        )
                    case "delete":
                        subscription_manager.delete_subscription(args.id)
            case _:
                parser.print_help()


if __name__ == "__main__":
    try:
        main()
    except ExCalError as e:
        sys.exit(f"Error: {e}")
