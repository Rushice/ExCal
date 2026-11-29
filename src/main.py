import argparse

from config import Config
from expense_tracker import ExpenseTracker
from interactive_mode import interactive_mode

def init_parsers() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
    description="Expense Tracker CLI - Manage your personal expenses",
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
Examples:
  %(prog)s -i                                    # Interactive mode
  %(prog)s add 45.50 "Food & Dining" "Lunch"     # Add expense
  %(prog)s view                                  # View all expenses
  %(prog)s view -c "Food & Dining"               # View by category
  %(prog)s summary -p month                      # Monthly summary
  %(prog)s delete 5                              # Delete expense by ID
        """,
    )

    # Interactive mode
    parser.add_argument(
        "-i", "--interactive", action="store_true", help="Run in interactive mode"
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

    # View
    view_parser = subparsers.add_parser("view", help="View all expenses")

    # List Categories
    view_category_parser = subparsers.add_parser("categories", help="View all categories")

    # Salary
    salary_parser = subparsers.add_parser("salary", help="Set or view salary")
    salary_parser.add_argument("amount", type=float, nargs="?", help="Set salary amount")
    salary_parser.add_argument("-d", "--date", type=str, help="YYYY-MM-DD, default: today")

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
    tracker = ExpenseTracker(config)

    if args.interactive:
        interactive_mode(tracker)

    else:
        match args.command:
            case "add":
                tracker.add_expense(
                    args.amount, args.category, args.description, args.date
                )
            case "delete":
                tracker.delete_expense(args.id)
            case "view":
                tracker.view_all_expenses()
            case "categories":
                tracker.list_categories()
            case "salary":
                if args.amount is not None:
                    tracker.set_salary(args.amount, args.date)
                else:
                    salary = tracker.get_salary(args.date)
                    if salary is not None:
                        print(f"Salary for {args.date or 'this month'}: ${salary:,.2f}")
                    else:
                        print(f"No salary set for {args.date or 'this month'}.")
            case _:
                parser.print_help()


if __name__ == "__main__":
    main()
