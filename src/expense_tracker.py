from builtins import ValueError, print
import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from datetime_parser import parse_datetime


class ExpenseTracker:
    def __init__(self, data_file: str = "expense-data/ExpensesData.json"):
        self.data_file = data_file
        self.expenses = self.load_expenses()

    def load_expenses(self) -> List[Dict]:
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print(f"Warning: Could not find {self.data_file}. Starting Fresh")
                return []
        return []

    def save_expenses(self) -> None:
        with open(self.data_file, "w") as f:
            json.dump(self.expenses, f, indent=2)

    def add_expense(
        self, amount: float, category: str, description: str, date: Optional[str] = None
    ) -> None:
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        else:
            try:
                date = parse_datetime(date).strftime("%Y-%m-%d")
            except ValueError:
                print("Error: invalid date format. use YYYY-MM-DD")
                return

        if amount <= 0:
            print("Error: Amount must be greater than 0")
            return

        expense_id = 0 if not self.expenses else self.expenses[-1]["id"] + 1
        expense = {
            "id": expense_id,
            "amount": round(amount, 2),
            "date": date,
            "category": category,
            "description": description,
        }

        self.expenses.append(expense)
        self.save_expenses()
        print(f"\n✓ Expense added successfully! (ID: {expense['id']})")

    def delete_expense(self, expense_id: int) -> None:
        for expense in self.expenses[:]:
            if expense["id"] == expense_id:
                self.expenses.remove(expense)
                print("✓ Expense deleted successfully!")
                break

        self.save_expenses()

    def view_all_expenses(self) -> None:
        """Display all expenses"""
        if not self.expenses:
            print("\nNo expenses recorded yet.")
            return

        print(
            f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}"
        )
        print("-" * 80)

        for expense in self.expenses:
            self._print_expense_line(expense)

        total = sum(e["amount"] for e in self.expenses)
        print("-" * 80)
        print(f"Total Expenses: ${total:,.2f}")

    def print_expense_line(self, id: int) -> None:
        for expense in self.expenses[:]:
            if expense["id"] == id:
                self._print_expense_line(expense)
                break

    def _print_expense(self, expense: Dict) -> None:
        """Print a single expense in detail"""
        print(f"  ID: {expense['id']}")
        print(f"  Date: {expense['date']}")
        print(f"  Category: {expense['category']}")
        print(f"  Amount: ${expense['amount']:,.2f}")
        print(f"  Description: {expense['description']}")

    def _print_expense_line(self, expense: Dict) -> None:
        """Print a single expense as a table row"""
        print(
            f"{expense['id']:<5} {expense['date']:<12} {expense['category']:<20} "
            f"${expense['amount']:<9,.2f} {expense['description']}"
        )
