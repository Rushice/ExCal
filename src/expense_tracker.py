from builtins import ValueError, print
import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from config import Config
from datetime_parser import parse_datetime
from expense import Expense


class ExpenseTracker:
    def __init__(self, config: Config):
        self.data_folder = config.data_folder
        self.categories = config.categories
        self.expenses_map: Dict[str, list] = {}

    def load_expenses(self, date_str: str) -> List[Expense]:
        path = os.path.join(self.data_folder, date_str)
        if not os.path.exists(self.data_folder):
            print(f"Warning: Could not find {self.data_folder}, Creating path")
            os.makedirs(self.data_folder)
        if not os.path.exists(path):
            print(f"Warning: Could not find {path}. Starting Fresh")
            return []
        try:
            with open(path, "r") as f:
                expenseList = [Expense.from_dict(e) for e in json.load(f)]
                self.expenses_map[date_str] = expenseList
                return expenseList
        except json.JSONDecodeError:
            print(f"Warning: Invalid JSON in {path}. Starting Fresh")
            return []

    def get_expenses(self, targetDate: datetime) -> List[Expense]:
        dateStr = targetDate.strftime("%Y-%m")
        if dateStr not in self.expenses_map:
            self.expenses_map[dateStr] = self.load_expenses(dateStr)
        return self.expenses_map[dateStr]

    def save_expenses(self, targetDate: datetime) -> None:
        date_str = targetDate.strftime("%Y-%m")
        path = os.path.join(self.data_folder, date_str)
        os.makedirs(os.path.dirname(path), exist_ok=True)

        expensesJSON = [e.to_dict() for e in self.get_expenses(targetDate)]
        print(expensesJSON)

        try:
            with open(path, "w") as f:
                json.dump(expensesJSON, f, indent=2)
        except Exception as e:
            print(f"Failed to save expenses: {expensesJSON}")
            print(f"Error: {e}")

    def add_expense(
        self,
        amount: float,
        category_index: int,
        description: str,
        date: Optional[str] = None,
    ) -> None:
        dt = self._validate_date(date)
        date = dt.strftime("%Y-%m-%d")
        if amount <= 0:
            print("Error: Amount must be greater than 0")
            return

        if category_index >= len(self.categories) or category_index < 0:
            print(f"Error: Category index {category_index} does not exist")

        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses could not be retrived, expense is not added")
            return

        expense_id = 0 if not expenses else expenses[-1].index + 1
        expense = Expense(
            expense_id,
            round(amount, 2),
            self.categories[category_index],
            description,
            date,
        )

        expenses.append(expense)
        self.save_expenses(dt)
        print(f"\n✓ Expense added successfully! (ID: {expense.index})")

    def delete_expense(self, expense_id: int, date: Optional[str] = None) -> None:
        dt = self._validate_date(date)
        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses is None, fail to delete expense")
            return

        for expense in expenses[:]:
            if expense.index == expense_id:
                expenses.remove(expense)
                print("✓ Expense deleted successfully!")
                break

        self.save_expenses(dt)

    def view_all_expenses(self, date: Optional[str] = None) -> None:
        dt = self._validate_date(date)
        expenses = self.get_expenses(dt)

        """Display all expenses"""
        if not expenses:
            print("\nNo expenses recorded yet.")
            return

        print(
            f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}"
        )
        print("-" * 80)

        for expense in expenses:
            self._print_expense_line(expense)

        total = sum(e.amount for e in expenses)
        print("-" * 80)
        print(f"Total Expenses: ${total:,.2f}")

    def print_expense_line(self, id: int, date: Optional[str] = None) -> None:
        dt = self._validate_date(date)
        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses cannot be retrived")
            return

        for expense in expenses[:]:
            if expense.index == id:
                self._print_expense_line(expense)
                break

    def list_categories(self) -> None:
        for i in range(0, len(self.categories)):
            print(f"{i}. {self.categories[i]}")

    def _print_expense(self, expense: Expense) -> None:
        """Print a single expense in detail"""
        print(f"  ID: {expense.index}")
        print(f"  Date: {expense.date}")
        print(f"  Category: {expense.category}")
        print(f"  Amount: ${expense.amount:,.2f}")
        print(f"  Description: {expense.description}")

    def _print_expense_line(self, expense: Expense) -> None:
        """Print a single expense as a table row"""
        print(
            f"{expense.index:<5} {expense.date:<12} {expense.category:<20} "
            f"${expense.amount:<9,.2f} {expense.description}"
        )

    def _validate_date(self, date: Optional[str]) -> datetime:
        if date is None:
            return datetime.now()
        try:
            dt = parse_datetime(date)
        except ValueError:
            raise Exception("Error: invalid date format. use YYYY-MM-DD")
        return dt
