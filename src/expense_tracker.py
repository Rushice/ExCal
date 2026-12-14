from builtins import ValueError, print
import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from category_manager import CategoryManager
from config import Config
from datetime_parser import parse_datetime
from expense import Expense
from subscriptions_manager import SubscriptionsManager


class ExpenseTracker:
    def __init__(self, config: Config, subscriptionsTracker: SubscriptionsManager, categoryManager: CategoryManager):
        self.data_folder = config.data_folder
        self.subscriptions_tracker = subscriptionsTracker
        self.categoryManager = categoryManager
        # Expenses map is a Dict mapping the Expense Date to the list of expenses
        self.expenses_map: Dict[str, list] = {}
        self.salary_map: Dict[str, Optional[float]] = {}

    def load_expenses(self, date_str: str) -> List[Expense]:
        path = os.path.join(self.data_folder, date_str)
        if not os.path.exists(self.data_folder):
            print(f"Warning: Could not find {self.data_folder}, Creating path")
            os.makedirs(self.data_folder)

        if not os.path.exists(path):
            return self.subscriptions_tracker.get_subscriptions()  # Return subscriptions if no expenses file exists
        try:
            with open(path, "r") as f:
                data = json.load(f)
                self.salary_map[date_str] = data.get("salary", 0)
                expenses = data.get("expenses", [])
                expenseList = [Expense.from_dict(e) for e in expenses]
                self.expenses_map[date_str] = expenseList
                return expenseList
        except json.JSONDecodeError:
            print(f"Warning: Invalid JSON in {path}. Starting Fresh")
            return self.subscriptions_tracker.get_subscriptions()  # Return subscriptions if JSON is invalid

    def get_expenses(self, targetDate: datetime) -> List[Expense]:
        dateStr = targetDate.strftime("%Y-%m")
        if dateStr not in self.expenses_map:
            self.expenses_map[dateStr] = self.load_expenses(dateStr)
        return self.expenses_map[dateStr]

    def get_salary(self, targetDate: datetime) -> Optional[float]:
        dateStr = targetDate.strftime("%Y-%m")
        if dateStr not in self.salary_map:
            self.load_expenses(dateStr)
        return self.salary_map.get(dateStr, 0)
    
    def save_expenses(self, targetDate: datetime) -> None:
        date_str = targetDate.strftime("%Y-%m")
        path = os.path.join(self.data_folder, date_str)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        expensesJSON = [e.to_dict() for e in self.get_expenses(targetDate)]

        try:
            with open(path, "w") as f:
                json.dump({"salary": self.salary_map.get(date_str, 0), "expenses": expensesJSON}, f, indent=2)
        except Exception as e:
            print(f"Failed to save expenses: {expensesJSON}")
            print(f"Error: {e}")

    def add_expense(
        self,
        amount: float,
        category: str,
        description: str,
        date: Optional[str] = None,
    ) -> None:
        dt = self._validate_date(date)
        date = dt.strftime("%Y-%m-%d")
        if amount <= 0:
            print("Error: Amount must be greater than 0")
            return

        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            print(f"Error: Category {category} does not exist")
            return

        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses could not be retrived, expense is not added")
            return

        expense = Expense(
            round(amount, 2),
            categoryObj.name,
            description,
            date,
        )

        expenses.append(expense)
        self.save_expenses(dt)
        print(f"\n✓ Expense added successfully!")

    def delete_expense(self, expense_id: int, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        year = datetime.now().year if inYear is None else int(inYear)
        month = datetime.now().month if inMonth is None else int(inMonth)
        dt = datetime(year, month, 1)
        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses is None, fail to delete expense")
            return
        
        expenses.remove(expenses[expense_id])
        print("✓ Expense deleted successfully!")
        self.save_expenses(dt)

    def view_all_expenses(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        year = datetime.now().year if inYear is None else int(inYear)
        month = datetime.now().month if inMonth is None else int(inMonth)
        dt = datetime(year, month, 1)

        expenses = []
        if month is not None:
            expenses = self.get_expenses(dt)
        else:
            # Yearly view: aggregate expenses from all months of the year
            for m in range(1, 13):
                expenses.extend(self.get_expenses(datetime(year, m, 1)))

        # Print the expenses in a formatted table
        if not expenses:
            print("\nNo expenses recorded yet.")
            return

        print(
            f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}"
        )
        print("-" * 80)

        for i, expense in enumerate(expenses):
            expense.print_expense_line(i)

        total = sum(e.amount for e in expenses)
        print("-" * 80)
        print(f"Total Expenses: ${total:,.2f}")

    def list_categories(self) -> None:
        self.categoryManager.print_categories()

    def set_salary(self, amount: float, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        year = datetime.now().year if inYear is None else int(inYear)
        month = datetime.now().month if inMonth is None else int(inMonth)
        dt = datetime(year, month, 1)

        date_str = dt.strftime("%Y-%m")
        if amount < 0:
            print("Error: Salary cannot be negative")
            return 
        
        old_salary = self.get_salary(dt)
        self.salary_map[date_str] = round(amount, 2)
        self.save_expenses(dt)
        print(f"Salary set from {old_salary:,.2f} to ${amount:,.2f} for {date_str}")

    def view_salary(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> Optional[float]:
        year = datetime.now().year if inYear is None else int(inYear)
        month = datetime.now().month if inMonth is None else int(inMonth)
        dt = datetime(year, month, 1)

        salary = self.get_salary(dt)
        if salary is None:
            print(f"\nNo salary set for {dt.strftime('%Y-%m')}.")
            return None
        print(f"\nSalary for {dt.strftime('%Y-%m')}: ${salary:,.2f}")
        return salary
    
    def view_summary(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        year = datetime.now().year if inYear is None else int(inYear)
        month = datetime.now().month if inMonth is None else int(inMonth)
        dt = datetime(year, month, 1)

        summary_expense_list = []
        if month is not None:
            summary_expense_list = self.get_expenses(datetime(year, month, 1))  # Ensure expenses are loaded for the month
        else:
            # Yearly summary: aggregate expenses from all months of the year
            for m in range(1, 13):
                summary_expense_list.extend(self.get_expenses(datetime(year, m, 1)))

        if not summary_expense_list:
            print(f"\nNo expenses recorded for {year}-{month if month else ''}.")
            return

        total_expenses = sum(e.amount for e in summary_expense_list)
        salary = self.get_salary(dt)
        remaining_budget = salary - total_expenses if salary is not None else None
        print(f"\nSummary for {year}-{month if month else ''}:")
        print(f"Total Expenses: ${total_expenses:,.2f}")
        if salary is not None:
            print(f"Salary: ${salary:,.2f}")
            print(f"Remaining Budget: ${remaining_budget:,.2f}")

    def print_expense_line(self, id: int, date: Optional[str] = None) -> None:
        dt = self._validate_date(date)
        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses cannot be retrived")
            return

        expenses[id].print_expense_line(id)

    def _print_expense(self, expense: Expense) -> None:
        """Print a single expense in detail"""
        print(f"  Date: {expense.date}")
        print(f"  Category: {expense.category}")
        print(f"  Amount: ${expense.amount:,.2f}")
        print(f"  Description: {expense.description}")

    def _validate_date(self, date: Optional[str]) -> datetime:
        if date is None:
            return datetime.now()
        try:
            dt = parse_datetime(date)
        except ValueError:
            raise Exception("Error: invalid date format. use YYYY-MM-DD")
        return dt
