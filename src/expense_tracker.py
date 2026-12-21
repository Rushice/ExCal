import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from amount import validate_amount
from category import PIGGY_BANK_CATEGORY
from category_manager import CategoryManager, match_name
from config import Config
from datetime_parser import parse_datetime
from errors import ExCalError
from expense import Expense, check_number
from periods import month_key, months_between, parse_month_start, parse_year, reportable_months
from piggy_bank import PiggyBank
from reports import (
    format_money,
    print_expenses,
    print_summary,
    warn_missing_months,
    warn_missing_salaries,
)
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
    """Stores the expenses and salary of each month, and runs the commands that use them."""

    def __init__(
        self,
        config: Config,
        subscriptions_manager: SubscriptionsManager,
        category_manager: CategoryManager,
    ):
        self.data_folder = Path(config.data_folder)
        self.goals = config.goals
        self.subscriptions_manager = subscriptions_manager
        self.category_manager = category_manager
        self.piggy_bank = PiggyBank(config)
        # Loaded months, by month key. A loaded month is always in both.
        self._expenses: Dict[str, List[Expense]] = {}
        self._salaries: Dict[str, float] = {}
        # The automatic deposits of loaded months that have never been saved, by month key
        self._unsaved_deposits: Dict[str, float] = {}

    # ── storage ───────────────────────────────────────────────────────────────

    def get_expenses(self, month: datetime) -> List[Expense]:
        self._load_month(month)
        return self._expenses[month_key(month)]

    def get_salary(self, month: datetime) -> float:
        self._load_month(month)
        return self._salaries[month_key(month)]

    def _load_month(self, month: datetime) -> None:
        key = month_key(month)
        if key in self._expenses:
            return

        path = self.data_folder / key
        if not path.exists():
            # A new month starts with the subscriptions that are active by then
            expenses = self.subscriptions_manager.get_subscriptions_for_month(
                month.year, month.month
            )
            self._expenses[key] = expenses
            self._salaries[key] = 0
            # Counted now, so the deposits the month started with reach the balance
            # even if the first change deletes one
            self._unsaved_deposits[key] = sum(
                e.amount for e in expenses if e.category == PIGGY_BANK_CATEGORY
            )
            return

        data = read_json(path)
        try:
            salary = data.get("salary")
            if salary is None:
                salary = 0
            check_number("salary", salary)
            expenses = [Expense.from_dict(e) for e in data.get("expenses", [])]
        except (AttributeError, TypeError) as e:
            raise corrupt_file_error(path, e) from e
        self._expenses[key] = expenses
        self._salaries[key] = salary

    def _save_month(self, month: datetime) -> None:
        key = month_key(month)
        data = {
            "salary": self._salaries[key],
            "expenses": [e.to_dict() for e in self._expenses[key]],
        }
        try:
            write_json(self.data_folder / key, data)
        except ExCalError:
            # Drop the unsaved changes so the next access reloads what is on disk
            del self._expenses[key], self._salaries[key]
            self._unsaved_deposits.pop(key, None)
            raise

        # Automatic deposits reach the balance when their month is first saved (ADR 0001)
        deposits = self._unsaved_deposits.pop(key, 0)
        if deposits:
            self.piggy_bank.adjust(deposits)

    def _saved_months(self) -> List[datetime]:
        """The months that have a file, in order."""
        if not self.data_folder.is_dir():
            return []
        names = sorted(p.name for p in self.data_folder.iterdir() if MONTH_FILE.fullmatch(p.name))
        return [datetime(int(name[:4]), int(name[5:]), 1) for name in names]

    # ── commands ──────────────────────────────────────────────────────────────

    def add_expense(
        self,
        amount: float,
        category: str,
        description: str,
        date: Optional[str] = None,
        from_piggy_bank: bool = False,
    ) -> None:
        day = datetime.now() if date is None else parse_datetime(date)
        expense = Expense(
            amount=validate_amount(amount),
            category=self.category_manager.match_category_name(category),
            description=description,
            date=day.strftime("%Y-%m-%d"),
            from_piggy_bank=from_piggy_bank,
        )
        expenses = self.get_expenses(day)
        if from_piggy_bank:
            self._check_purchase(expense, day)
        expenses.append(expense)
        # The month is saved first, so a failure can only leave the balance behind
        self._save_month(day)
        if expense.category == PIGGY_BANK_CATEGORY:
            self.piggy_bank.adjust(expense.amount)
        paid = ""
        if expense.from_piggy_bank:
            self.piggy_bank.adjust(-expense.amount)
            paid = ", paid from the piggy bank"
        print(f"\n✓ Added {format_money(expense.amount)} to {expense.category} on {expense.date}{paid}")

    def _check_purchase(self, expense: Expense, month: datetime) -> None:
        """Refuse a piggy bank purchase that is a deposit or more than the balance."""
        if expense.category == PIGGY_BANK_CATEGORY:
            raise ExCalError(
                f"A deposit into {PIGGY_BANK_CATEGORY} can't be paid from the piggy bank"
            )
        # Saving the month adds its automatic deposits before the purchase comes out
        balance = self.piggy_bank.balance + self._unsaved_deposits.get(month_key(month), 0)
        if expense.amount > round(balance, 2):
            raise ExCalError(
                f"Can't pay {format_money(expense.amount)} from the piggy bank: "
                f"there is only {format_money(balance)} in the piggy bank"
            )

    def delete_expense(
        self, expense_id: int, year: Optional[str] = None, month: Optional[str] = None
    ) -> None:
        if year is not None and month is None:
            # IDs are per month, so do not guess which month of the year was meant
            raise ExCalError("Choose the month to delete from with -m")
        target = parse_month_start(year, month)
        expenses = self.get_expenses(target)
        if not 0 <= expense_id < len(expenses):
            raise ExCalError(f"No expense with ID {expense_id} in {month_key(target)}")

        expense = expenses.pop(expense_id)
        self._save_month(target)
        if expense.category == PIGGY_BANK_CATEGORY:
            # Never refused, so that a mistaken deposit can always be removed
            self.piggy_bank.adjust(-expense.amount)
        elif expense.from_piggy_bank:
            self.piggy_bank.adjust(expense.amount)
        print("✓ Expense deleted successfully!")

    def view_all_expenses(
        self,
        year: Optional[str] = None,
        month: Optional[str] = None,
        categories: Optional[List[str]] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        sort: Optional[str] = None,
        reverse: bool = False,
    ) -> None:
        if from_date is None and to_date is None:
            _, months = self._months_in_period(year, month)
            first = last = None
        elif year is not None or month is not None:
            raise ExCalError("Use either --from/--to or -y/-m, not both")
        else:
            months, first, last = self._months_in_range(from_date, to_date)

        # IDs restart every month, matching what delete expects. They are assigned
        # before filtering and sorting so that they stay valid for delete.
        rows = [(i, e) for m in months for i, e in enumerate(self.get_expenses(m))]

        if categories:
            wanted = self._match_categories(categories, [e for _, e in rows])
            rows = [(i, e) for i, e in rows if e.category.casefold() in wanted]
        if first is not None:
            rows = [(i, e) for i, e in rows if e.date >= first]
        if last is not None:
            rows = [(i, e) for i, e in rows if e.date <= last]

        if sort is not None:
            rows.sort(key=lambda row: SORT_KEYS[sort](row[1]), reverse=reverse)
        elif reverse:
            rows.reverse()

        if rows:
            print_expenses(rows)
        elif categories or first is not None:
            print("\nNo matching expenses.")
        else:
            print("\nNo expenses recorded yet.")

    def set_salary(
        self, amount: float, year: Optional[str] = None, month: Optional[str] = None
    ) -> None:
        target = parse_month_start(year, month)
        amount = validate_amount(amount, allow_zero=True)

        old_salary = self.get_salary(target)
        self._salaries[month_key(target)] = amount
        self._save_month(target)
        print(
            f"✓ Salary set from {format_money(old_salary)} to {format_money(amount)} "
            f"for {month_key(target)}"
        )

    def view_salary(self, year: Optional[str] = None, month: Optional[str] = None) -> None:
        target = parse_month_start(year, month)
        print(f"\nSalary for {month_key(target)}: {format_money(self.get_salary(target))}")

    def view_summary(self, year: Optional[str] = None, month: Optional[str] = None) -> None:
        label, months = self._months_in_period(year, month)
        expenses = [e for m in months for e in self.get_expenses(m)]
        salary = sum(self.get_salary(m) for m in months)
        if not expenses and not salary:
            print(f"\nNo expenses recorded for {label}.")
            return

        # Only months with expenses matter: they count against the other months' salary
        no_salary = [m for m in months if self.get_expenses(m) and not self.get_salary(m)]
        if salary and no_salary:
            warn_missing_salaries(no_salary)
        print_summary(
            label,
            expenses,
            salary,
            self.goals,
            self.category_manager,
            self.piggy_bank.balance,
        )

    # ── choosing what to report on ────────────────────────────────────────────

    def _months_in_period(
        self, year: Optional[str], month: Optional[str]
    ) -> Tuple[str, List[datetime]]:
        """Return a label and the months to report on. A year without a month means all of it."""
        if year is None or month is not None:
            target = parse_month_start(year, month)
            return month_key(target), [target]

        number = parse_year(year)
        start, end = datetime(number, 1, 1), datetime(number, 12, 1)
        # Months still to come are expected to be missing, so only check up to now
        self._warn_unsaved_months(start, min(end, datetime.now()))
        return str(number), reportable_months(start, end, self._saved_months())

    def _months_in_range(
        self, from_date: Optional[str], to_date: Optional[str]
    ) -> Tuple[List[datetime], str, Optional[str]]:
        """Return the months to read, the first date, and the last date if there is one."""
        if from_date is None:
            raise ExCalError("--to needs a start date. Add --from")
        start = parse_datetime(from_date)
        end = None if to_date is None else parse_datetime(to_date)
        if end is not None and end < start:
            raise ExCalError("--from must not be after --to")

        self._warn_unsaved_months(start, end or datetime.now())
        months = reportable_months(start, end or datetime.max, self._saved_months())
        return months, start.strftime("%Y-%m-%d"), end and end.strftime("%Y-%m-%d")

    def _warn_unsaved_months(self, start: datetime, end: datetime) -> None:
        saved = set(self._saved_months())
        warn_missing_months([m for m in months_between(start, end) if m not in saved])

    def _match_categories(self, names: List[str], expenses: List[Expense]) -> Set[str]:
        """
        Return the category names in a form that ignores case.

        Categories that are only used by the given expenses are accepted too, so
        that expenses can still be found after their category leaves the config.
        """
        known = [c.name for c in self.category_manager.categories]
        known += [e.category for e in expenses]
        return {match_name(name, known).casefold() for name in names}
