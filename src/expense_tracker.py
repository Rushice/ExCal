from builtins import ValueError, print
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from amount import validate_amount
from category_manager import CategoryManager
from config import Config
from datetime_parser import parse_datetime
from errors import ExCalError
from expense import Expense
from storage import corrupt_file_error, read_json, write_json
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
            # A new month starts with the subscriptions that are active by then
            month = datetime.strptime(date_str, "%Y-%m")
            return self.subscriptions_tracker.get_subscriptions_for_month(month.year, month.month)

        data = read_json(path)
        try:
            salary = data.get("salary", 0)
            expenseList = [Expense.from_dict(e) for e in data.get("expenses", [])]
        except (AttributeError, TypeError) as e:
            raise corrupt_file_error(path, e) from e

        self.salary_map[date_str] = salary
        self.expenses_map[date_str] = expenseList
        return expenseList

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
        expensesJSON = [e.to_dict() for e in self.get_expenses(targetDate)]

        try:
            write_json(path, {"salary": self.salary_map.get(date_str, 0), "expenses": expensesJSON})
        except ExCalError:
            # Drop the unsaved changes so the next access reloads what is on disk
            self.expenses_map.pop(date_str, None)
            self.salary_map.pop(date_str, None)
            raise

    def add_expense(
        self,
        amount: float,
        category: str,
        description: str,
        date: Optional[str] = None,
    ) -> None:
        dt = self._validate_date(date)
        date = dt.strftime("%Y-%m-%d")
        amount = validate_amount(amount)

        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            raise ExCalError(f"Category {category} does not exist")

        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses could not be retrived, expense is not added")
            return

        expense = Expense(
            amount,
            categoryObj.name,
            description,
            date,
        )

        expenses.append(expense)
        self.save_expenses(dt)
        print(f"\n✓ Expense added successfully!")

    def delete_expense(self, expense_id: int, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        if inYear is not None and inMonth is None:
            # IDs are per month, so do not guess which month of the year was meant
            raise ExCalError("Choose the month to delete from with -m")
        dt = self._parse_target(inYear, inMonth)
        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses is None, fail to delete expense")
            return
        
        if not 0 <= expense_id < len(expenses):
            raise ExCalError(f"No expense with ID {expense_id} in {dt.strftime('%Y-%m')}")

        expenses.pop(expense_id)
        self.save_expenses(dt)
        print("✓ Expense deleted successfully!")

    def view_all_expenses(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        _, months = self._parse_period(inYear, inMonth)
        # IDs restart every month, matching what delete expects
        rows = [(i, e) for m in months for i, e in enumerate(self.get_expenses(m))]

        # Print the expenses in a formatted table
        if not rows:
            print("\nNo expenses recorded yet.")
            return

        print(
            f"\n{'ID':<5} {'Date':<12} {'Category':<20} {'Amount':<10} {'Description'}"
        )
        print("-" * 80)

        for i, expense in rows:
            expense.print_expense_line(i)

        total = sum(e.amount for _, e in rows)
        print("-" * 80)
        print(f"Total Expenses: ${total:,.2f}")

    def list_categories(self) -> None:
        self.categoryManager.print_categories()

    def set_salary(self, amount: float, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        dt = self._parse_target(inYear, inMonth)

        date_str = dt.strftime("%Y-%m")
        amount = validate_amount(amount, allow_zero=True)

        old_salary = self.get_salary(dt)
        self.salary_map[date_str] = amount
        self.save_expenses(dt)
        print(f"Salary set from {old_salary:,.2f} to ${amount:,.2f} for {date_str}")

    def view_salary(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> Optional[float]:
        dt = self._parse_target(inYear, inMonth)

        salary = self.get_salary(dt)
        if salary is None:
            print(f"\nNo salary set for {dt.strftime('%Y-%m')}.")
            return None
        print(f"\nSalary for {dt.strftime('%Y-%m')}: ${salary:,.2f}")
        return salary
    
    def view_summary(self, inYear: Optional[str] = None, inMonth: Optional[str] = None) -> None:
        label, months = self._parse_period(inYear, inMonth)
        summary_expense_list = [e for m in months for e in self.get_expenses(m)]

        if not summary_expense_list:
            print(f"\nNo expenses recorded for {label}.")
            return

        total_expenses = sum(e.amount for e in summary_expense_list)
        salary = sum(self.get_salary(m) or 0 for m in months)
        print(f"\nSummary for {label}:")
        print(f"Total Expenses: ${total_expenses:,.2f}")
        print(f"Salary: ${salary:,.2f}")
        print(f"Remaining Budget: ${salary - total_expenses:,.2f}")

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
            raise ExCalError(f"Invalid date '{date}'. Use YYYY-MM-DD")
        return dt

    def _parse_year(self, inYear: Optional[str]) -> int:
        if inYear is None:
            return datetime.now().year
        try:
            year = int(inYear)
        except ValueError:
            year = 0
        if not 1000 <= year <= 9999:
            raise ExCalError(f"Invalid year '{inYear}'. Use YYYY")
        return year

    def _parse_month(self, inMonth: Optional[str]) -> int:
        if inMonth is None:
            return datetime.now().month
        try:
            month = int(inMonth)
        except ValueError:
            month = 0
        if not 1 <= month <= 12:
            raise ExCalError(f"Invalid month '{inMonth}'. Use a number from 1 to 12")
        return month

    def _parse_target(self, inYear: Optional[str], inMonth: Optional[str]) -> datetime:
        """Return the first day of the chosen month, defaulting to the current year and month."""
        return datetime(self._parse_year(inYear), self._parse_month(inMonth), 1)

    def _parse_period(self, inYear: Optional[str], inMonth: Optional[str]) -> Tuple[str, List[datetime]]:
        """
        Return a label and the months to report on.

        A year without a month means the whole year. Months that have not started
        yet are left out unless they have a file, so that the totals do not count
        subscription charges that are still to come.
        """
        if inYear is None or inMonth is not None:
            target = self._parse_target(inYear, inMonth)
            return target.strftime("%Y-%m"), [target]

        year = self._parse_year(inYear)
        months = [datetime(year, m, 1) for m in range(1, 13)]
        now = datetime.now()
        return str(year), [
            m for m in months
            if m <= now or os.path.exists(os.path.join(self.data_folder, m.strftime("%Y-%m")))
        ]
