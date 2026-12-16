from builtins import ValueError, print
import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple
from amount import validate_amount
from category import BudgetBracket
from category_manager import CategoryManager, match_name
from config import Config
from datetime_parser import parse_datetime
from errors import ExCalError
from expense import Expense, check_number
from storage import corrupt_file_error, read_json, write_json
from subscriptions_manager import SubscriptionsManager


# The name of a month's data file, such as 2026-03
MONTH_FILE = re.compile(r"[1-9][0-9]{3}-(0[1-9]|1[0-2])")

# The ways expenses can be sorted. Ties are broken by date.
SORT_KEYS = {
    "date": lambda e: e.date,
    "amount": lambda e: (e.amount, e.date),
    "category": lambda e: (e.category.casefold(), e.date),
    "description": lambda e: (e.description.casefold(), e.date),
}


class ExpenseTracker:
    def __init__(self, config: Config, subscriptionsTracker: SubscriptionsManager, categoryManager: CategoryManager):
        self.data_folder = config.data_folder
        self.goals = config.goals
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
            salary = data.get("salary")
            if salary is None:
                salary = 0
            check_number("salary", salary)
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

        category = self.categoryManager.match_category_name(category)

        expenses = self.get_expenses(dt)
        if expenses is None:
            print("Error: Expenses could not be retrived, expense is not added")
            return

        expense = Expense(
            amount,
            category,
            description,
            date,
        )

        expenses.append(expense)
        self.save_expenses(dt)
        print(f"\n✓ Added {self._money(amount)} to {category} on {date}")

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

    def view_all_expenses(
        self,
        inYear: Optional[str] = None,
        inMonth: Optional[str] = None,
        categories: Optional[List[str]] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        sort: Optional[str] = None,
        reverse: bool = False,
    ) -> None:
        if from_date is None and to_date is None:
            _, months = self._parse_period(inYear, inMonth)
            start = end = None
        else:
            if inYear is not None or inMonth is not None:
                raise ExCalError("Use either --from/--to or -y/-m, not both")
            months, start, end = self._parse_date_range(from_date, to_date)

        # IDs restart every month, matching what delete expects. They are assigned
        # before filtering and sorting so that they stay valid for delete.
        rows = [(i, e) for m in months for i, e in enumerate(self.get_expenses(m))]

        if categories:
            wanted = self._parse_category_filter(categories, [e for _, e in rows])
            rows = [(i, e) for i, e in rows if e.category.casefold() in wanted]
        if start is not None:
            rows = [(i, e) for i, e in rows if e.date >= start]
        if end is not None:
            rows = [(i, e) for i, e in rows if e.date <= end]

        if sort is not None:
            rows.sort(key=lambda row: SORT_KEYS[sort](row[1]), reverse=reverse)
        elif reverse:
            rows.reverse()

        # Print the expenses in a formatted table
        if not rows:
            filtered = categories or start is not None
            print("\nNo matching expenses." if filtered else "\nNo expenses recorded yet.")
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

        total_expenses = sum(e.amount for e in summary_expense_list)
        salary = sum(self.get_salary(m) or 0 for m in months)
        if not summary_expense_list and not salary:
            print(f"\nNo expenses recorded for {label}.")
            return

        if salary:
            # Only months with expenses matter: they count against the other months' salary
            no_salary = [m for m in months if self.get_expenses(m) and not self.get_salary(m)]
            if no_salary:
                print(
                    f"Warning: No salary set for {self._format_months(no_salary)}. "
                    "Goals and remaining budget will look worse than they are."
                )

        print(f"\nSummary for {label}:")
        print(f"Total Expenses: ${total_expenses:,.2f}")
        print(f"Salary: ${salary:,.2f}")
        print(f"Remaining Budget: {self._money(salary - total_expenses)}")
        self._print_breakdown(summary_expense_list, total_expenses, salary)

    def _print_breakdown(self, expenses: List[Expense], total: float, salary: float) -> None:
        """
        Print the total of each budget bracket and its categories, largest category first.

        With a salary, the remaining budget counts as savings and each bracket is
        compared with its goal. Without one, only shares of the expenses are shown.
        """
        # Always show every bracket, so that an empty one is visible
        brackets: Dict[str, Dict[str, float]] = {bracket: {} for bracket in BudgetBracket}
        for expense in expenses:
            category = self.categoryManager.get_category(expense.category)
            bracket = category.budget_bracket if category else "not in config"
            amounts = brackets.setdefault(bracket, {})
            amounts[expense.category] = amounts.get(expense.category, 0) + expense.amount

        base = salary or total
        header = f"\n{'Category':<24} {'Amount':>14} {'% of salary' if salary else '% of expenses':>14}"
        if salary:
            header += f" {'Goal':>7}  Compared with goal"
        print(header)
        print("-" * (82 if salary else 54))

        for bracket, amounts in brackets.items():
            rows = sorted(amounts.items(), key=lambda item: (-item[1], item[0]))
            if salary and bracket == BudgetBracket.SAVINGS:
                rows.append(("Remaining budget", salary - total))

            bracket_total = sum(amount for _, amount in rows)
            line = self._breakdown_line(bracket.capitalize(), bracket_total, base)
            if salary and isinstance(bracket, BudgetBracket):
                goal = self.goals[bracket]
                line += f" {f'{goal:g}%':>7}  {self._compare_with_goal(bracket, bracket_total, salary * goal / 100)}"
            print(line)
            for name, amount in rows:
                print(self._breakdown_line(f"  {name}", amount, base))

    def _breakdown_line(self, name: str, amount: float, base: float) -> str:
        share = amount / base if base else 0
        return f"{name:<24} {self._money(amount):>14} {f'{share:.1%}':>14}"

    def _compare_with_goal(self, bracket: str, amount: float, goal: float) -> str:
        """Needs and wants are limits to stay under, while savings is a target to reach."""
        difference = round(amount - goal, 2)
        if difference == 0:
            return "on target"
        if bracket == BudgetBracket.SAVINGS:
            word = "above" if difference > 0 else "short"
        else:
            word = "over" if difference > 0 else "left"
        return f"{self._money(abs(difference))} {word}"

    @staticmethod
    def _money(amount: float) -> str:
        return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"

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
        start, end = datetime(year, 1, 1), datetime(year, 12, 1)
        # Months still to come are expected to be missing, so only check up to now
        self._warn_missing_months(start, min(end, datetime.now()))
        return str(year), self._reportable_months(start, end)

    def _parse_date_range(
        self, from_date: Optional[str], to_date: Optional[str]
    ) -> Tuple[List[datetime], str, Optional[str]]:
        """Return the months to read, the first date, and the last date if there is one."""
        if from_date is None:
            raise ExCalError("--to needs a start date. Add --from")
        start = self._validate_date(from_date)
        end = None if to_date is None else self._validate_date(to_date)
        if end is not None and end < start:
            raise ExCalError("--from must not be after --to")

        self._warn_missing_months(start, end or datetime.now())
        months = self._reportable_months(start, end or datetime.max)
        return months, start.strftime("%Y-%m-%d"), end and end.strftime("%Y-%m-%d")

    def _reportable_months(self, start: datetime, end: datetime) -> List[datetime]:
        """The months from start to end, leaving out future ones that have no file."""
        now = datetime.now()
        first = datetime(start.year, start.month, 1)
        future = [m for m in self._saved_months() if m > now and first <= m <= end]
        return self._months_between(start, min(end, now)) + future

    def _warn_missing_months(self, start: datetime, end: datetime) -> None:
        """Warn about the months from start to end that have no file."""
        now = datetime.now()
        saved = set(self._saved_months())
        missing = [m for m in self._months_between(start, end) if m not in saved]
        started = [m for m in missing if m <= now]
        future = [m for m in missing if m > now]
        if started:
            print(f"Warning: No saved data for {self._format_months(started)}. Only subscription charges are included.")
        if future:
            print(f"Warning: No saved data for {self._format_months(future)}. Skipped because it is in the future.")

    @staticmethod
    def _format_months(months: List[datetime]) -> str:
        """Format months in order, joining consecutive ones into ranges."""
        runs: List[List[datetime]] = []
        for month in months:
            previous = runs[-1][-1] if runs else None
            if previous and (month.year - previous.year) * 12 + month.month - previous.month == 1:
                runs[-1].append(month)
            else:
                runs.append([month])
        return ", ".join(
            f"{run[0]:%Y-%m}" if len(run) == 1 else f"{run[0]:%Y-%m} to {run[-1]:%Y-%m}"
            for run in runs
        )

    def _saved_months(self) -> List[datetime]:
        """The months that have a file, in order."""
        if not os.path.isdir(self.data_folder):
            return []
        names = sorted(n for n in os.listdir(self.data_folder) if MONTH_FILE.fullmatch(n))
        return [datetime(int(name[:4]), int(name[5:]), 1) for name in names]

    @staticmethod
    def _months_between(start: datetime, end: datetime) -> List[datetime]:
        first = start.year * 12 + start.month - 1
        last = end.year * 12 + end.month - 1
        return [datetime(n // 12, n % 12 + 1, 1) for n in range(first, last + 1)]

    def _parse_category_filter(self, names: List[str], expenses: List[Expense]) -> Set[str]:
        """
        Return the category names in a form that ignores case.

        Categories that are only used by the given expenses are accepted too, so
        that expenses can still be found after their category leaves the config.
        """
        known = [c.name for c in self.categoryManager.categories]
        known += [e.category for e in expenses]
        return {match_name(name, known).casefold() for name in names}
