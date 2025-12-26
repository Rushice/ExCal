import ExpenseTracker
import argparse


def main():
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

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    add_parser = subparsers.add_parser("add", help="Add a new expense")
    add_parser.add_argument("amount", type=float)
    add_parser.add_argument("category", type=str)
    add_parser.add_argument("description", type=str)
    add_parser.add_argument("-d", "--date", type=str, help="YYYY-MM-DD, default: today")

    delete_parser = subparsers.add_parser("delete", help="Delete an expense")
    delete_parser.add_argument("id", type=int, help="ID to delete")

    view_parser = subparsers.add_parser("view", help="View all expenses")

    args = parser.parse_args()

    tracker = ExpenseTracker.ExpenseTracker()

    match args.command:
        case "add":
            tracker.add_expense(args.amount, args.category, args.description, args.date)
        case "delete":
            tracker.delete_expense(args.id)
        case "view":
            tracker.view_all_expenses()


if __name__ == "__main__":
    main()
