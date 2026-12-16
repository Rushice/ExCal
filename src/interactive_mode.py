from expense_tracker import ExpenseTracker

# ── commands ──────────────────────────────────────────────────────────────────
# (TODO - move all command code here instead of being in the loop)


# ── main loop ─────────────────────────────────────────────────────────────────
def interactive_mode(tracker: ExpenseTracker):
    """Run the application in interactive mode"""
    print("\n" + "=" * 60)
    print("         EXPENSE TRACKER - Interactive Mode")
    print("=" * 60)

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
            choice = input("\nEnter your choice: ").strip()

            # match choice:
            #     case "1" | "add":
            #         amount = float(input("Enter amount: $"))
            #         tracker.list_categories()
            #         category = int(input("Enter category index: "))
            #         description = input("Enter description: ").strip()
            #         date_input = input(
            #             "Enter date (YYYY-MM-DD), defaults to current date: "
            #         ).strip()
            #         date = date_input if date_input else None
            #         tracker.add_expense(amount, category, description, date)

            #     case "2" | "delete":
            #         expense_id = int(input("Enter expense ID to  delete: "))
            #         print("Selected Expense")
            #         tracker.print_expense_line(expense_id)
            #         confirm = input(
            #             f"Are your sure you want to delete expense #{expense_id}? (y/n)"
            #         )
            #         if confirm.lower() == "y":
            #             tracker.delete_expense(expense_id)

            #     case "3" | "view":
            #         tracker.view_all_expenses()

            #     case "0" | "exit":
            #         print("\nExiting.,..")
            #         break

            #     case _:
            #         print("\nInvalid choice, try again.")

        except ValueError as e:
            print(f"\nError: Invalid input - {e}")
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
