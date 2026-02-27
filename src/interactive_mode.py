from expense_tracker import ExpenseTracker
try:
    import readline
except ImportError:
    try:
        import pyreadline3 as readline
    except ImportError:
        readline = None
        print("Warning: readline not available, no tab completion.")

from enum import Enum

# ── shared state ──────────────────────────────────────────────────────────────
class State(Enum):
    NONE = 0
    COMMAND = 1
    CATEGORY = 2

class AppState():
    def __init__(self):
        self.state = State.COMMAND
        self.options = []
    
    def updateState(self, state, options):
        self.state = state
        self.options = options

currState = AppState() 
# ── completer ─────────────────────────────────────────────────────────────────
def completer(text, state):
    options = currState.options
    matches = [opt for opt in options if opt.lower().startswith(text.lower())]
    return matches[state] if state < len(matches) else None

# ── commands ──────────────────────────────────────────────────────────────────
# (TODO - move all command code here instead of being in the loop)

# ── main loop ─────────────────────────────────────────────────────────────────
def interactive_mode(tracker: ExpenseTracker):
    """Run the application in interactive mode"""
    print("\n" + "=" * 60)
    print("         EXPENSE TRACKER - Interactive Mode")
    print("=" * 60)

    readline.set_completer(completer)
    readline.parse_and_bind("tab: complete")
    
    COMMANDS = ["add", "delete", "view", "exit"]
    CATEGORIES = tracker.categories

    while True:
        print("\n" + "-" * 60)
        print("1. Add Expense")
        print("2. Delete Expense")
        print("3. View All Expenses")
        # print("3. View by Category")
        # print("4. View by Date Range")
        # print("5. Delete Expense")
        # print("6. Monthly Summary")
        # print("7. Yearly Summary")
        # print("8. All-Time Summary")
        # print("9. List Categories")
        # print("0. Exit")
        print("-" * 60)

        try:
            currState.updateState(State.COMMAND, COMMANDS)
            choice = input("\nEnter your choice: ").strip()
            currState.updateState(State.NONE, [])
            
            match choice:
                case "1" | "add":
                    amount = float(input("Enter amount: $"))
                    currState.updateState(State.CATEGORY, CATEGORIES)
                    category = input("Enter category: ").strip()
                    currState.updateState(State.NONE, [])
                    description = input("Enter description: ").strip()
                    date_input = input(
                        "Enter date (YYYY-MM-DD), defaults to current date: "
                    ).strip()
                    date = date_input if date_input else None
                    tracker.add_expense(amount, category, description, date)

                case "2" | "delete":
                    expense_id = int(input("Enter expense ID to  delete: "))
                    print("Selected Expense")
                    tracker.print_expense_line(expense_id)
                    confirm = input(
                        f"Are your sure you want to delete expense #{expense_id}? (y/n)"
                    )
                    if confirm.lower() == "y":
                        tracker.delete_expense(expense_id)

                case "3" | "view":
                    tracker.view_all_expenses()

                case "0" | "exit":
                    print("\nExiting.,..")
                    break

                case _:
                    print("\nInvalid choice, try again.")

        except ValueError as e:
            print(f"\nError: Invalid input - {e}")
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
