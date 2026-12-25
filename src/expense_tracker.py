import math
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from typing import Dict, Iterator, List, Optional, Set

from amount import format_money, validate_amount
from category_manager import CategoryManager, match_name
from config import Config
from datetime_parser import parse_datetime
from errors import ExCalError, NotFoundError, warnings_kept
from expense import Expense
from periods import (
    month_key,
    months_between,
    parse_month_key,
    parse_month_start,
    parse_period_key,
    parse_year,
    saved_months_between,
    shift_month,
)
from piggy_bank import PiggyBank
from reports import ReportPeriod, missing_month_warnings, missing_salary_warning, summarise
from results import (
    AmountChange,
    Deposit,
    ExpenseList,
    MonthSalary,
    MonthView,
    PiggyBankView,
    Summary,
    SummaryView,
)
from store import Store
from subscriptions_manager import SubscriptionsManager

# The ways expenses can be sorted. Ties are broken by date.
SORT_KEYS = {
    "date": lambda e: e.date,
    "amount": lambda e: (e.amount, e.date),
    "category": lambda e: (e.category.casefold(), e.date),
    "description": lambda e: (e.description.casefold(), e.date),
}


class ExpenseTracker:
    """Runs the commands that use the expenses, salary and piggy bank deposits of each month."""

    def __init__(
        self,
        config: Config,
        store: Store,
        subscriptions_manager: SubscriptionsManager,
        category_manager: CategoryManager,
    ):
        self.goals = config.goals
        self.store = store
        self.subscriptions_manager = subscriptions_manager
        self.category_manager = category_manager
        self.piggy_bank = PiggyBank(store)

    # ── months ────────────────────────────────────────────────────────────────

    def get_expenses(self, month: datetime) -> List[Expense]:
        return self.store.get_expenses(month_key(month))

    def get_salary(self, month: datetime) -> float:
        return self.store.get_salary(month_key(month))

    def get_deposits(self, month: datetime) -> float:
        """The month's running total of piggy bank deposits."""
        return self.store.get_deposits(month_key(month))

    def _ensure_saved(self, month: datetime) -> None:
        """
        Save the month if it isn't yet, with the subscriptions that are active by then.

        This is part of a larger change, so call it in its transaction.
        """
        key = month_key(month)
        if self.store.is_saved_month(key):
            return
        self.store.add_month(key)
        for charge in self._new_charges(month):
            self.store.add_expense(key, charge)

    def _new_charges(self, month: datetime) -> List[Expense]:
        """The subscriptions that saving the month for the first time adds to it."""
        return self.subscriptions_manager.get_subscriptions_for_month(month.year, month.month)

    def _saved_months(self) -> List[datetime]:
        """The saved months, in order."""
        return [datetime.strptime(key, "%Y-%m") for key in self.store.get_saved_months()]

    # ── commands ──────────────────────────────────────────────────────────────

    def add_expense(
        self,
        amount: float,
        category: str,
        description: str,
        date: Optional[str] = None,
        from_piggy_bank: bool = False,
        form_token: Optional[str] = None,
    ) -> Expense:
        day = datetime.now() if date is None else parse_datetime(date)
        expense = Expense(
            amount=validate_amount(amount),
            category=self.category_manager.match_category_name(category),
            description=description,
            date=day.strftime("%Y-%m-%d"),
            from_piggy_bank=from_piggy_bank,
        )
        with self.store.write_transaction(form_token):
            if from_piggy_bank:
                self.piggy_bank.check_purchase(expense)
            self._ensure_saved(day)
            self.store.add_expense(month_key(day), expense)
            self.piggy_bank.record(expense)
        return expense

    def edit_expense(
        self,
        expense_id: int,
        amount: Optional[float] = None,
        category: Optional[str] = None,
        description: Optional[str] = None,
        date: Optional[str] = None,
    ) -> Expense:
        """
        Change the given details of an expense, which keeps its ID, and return it as it is now.

        A category that is the same as before isn't checked, as it may have left the config.
        """
        if amount is None and category is None and description is None and date is None:
            raise ExCalError(
                "Nothing to change. Give a new amount, category, description or date"
            )
        with self.store.write_transaction():
            old = self._find_expense(expense_id)
            new = replace(old)
            if amount is not None:
                new.amount = validate_amount(amount)
            if category is not None and category != old.category:
                new.category = self.category_manager.match_category_name(category)
            if description is not None:
                new.description = description
            if date is not None:
                new.date = parse_datetime(date).strftime("%Y-%m-%d")

            day = datetime.strptime(new.date, "%Y-%m-%d")
            self._ensure_saved(day)
            self.store.update_expense(month_key(day), new)
            self.piggy_bank.change_purchase(old, new)
        return new

    def delete_expense(self, expense_id: int) -> None:
        with self.store.write_transaction():
            expense = self._find_expense(expense_id)
            self.store.delete_expense(expense_id)
            self.piggy_bank.unrecord(expense)

    def _find_expense(self, expense_id: int) -> Expense:
        expense = self.store.find_expense(expense_id)
        if expense is None:
            raise NotFoundError(f"No expense with ID {expense_id}")
        return expense

    def view_all_expenses(
        self,
        year: Optional[str] = None,
        month: Optional[str] = None,
        categories: Optional[List[str]] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        sort: Optional[str] = None,
        reverse: bool = False,
    ) -> ExpenseList:
        with self.store.read_transaction():
            if from_date is None and to_date is None:
                period = self._period(year, month)
            elif year is not None or month is not None:
                raise ExCalError("Use either --from/--to or -y/-m, not both")
            else:
                period = self._date_range(from_date, to_date)
            with warnings_kept(period.warnings):
                expenses = [e for m in period.months for e in self.get_expenses(m)]
                wanted = self._match_categories(categories or [], expenses)
                return self._list_expenses(period, expenses, wanted, sort, reverse)

    def view_month(
        self,
        month: Optional[str] = None,
        categories: Optional[List[str]] = None,
        sort: Optional[str] = None,
        reverse: bool = False,
    ) -> MonthView:
        """Return everything about a month, given as YYYY-MM, as it is at one moment."""
        target = parse_month_key(month)
        if sort is not None and sort not in SORT_KEYS:
            *others, last = SORT_KEYS
            raise ExCalError(f"Can't sort by '{sort}'. Use {', '.join(others)} or {last}")

        with self.store.read_transaction():
            period = self._month_period(target)
            is_saved = bool(period.months)
            in_month = self.get_expenses(target)
            with warnings_kept(period.warnings):
                wanted = self._match_categories(categories or [], in_month)
                expenses = self._list_expenses(period, in_month, wanted, sort, reverse)
            coming = [] if is_saved else self._new_charges(target)
            salary = self.get_salary(target)

        choices = self._known_categories(in_month)
        previous, following = shift_month(target, -1), shift_month(target, 1)
        return MonthView(
            month=month_key(target),
            previous=previous and month_key(previous),
            next=following and month_key(following),
            is_saved=is_saved,
            expenses=expenses,
            salary=salary,
            coming_subscriptions=coming,
            category_choices=choices,
            chosen_categories=[name for name in choices if name.casefold() in wanted],
        )

    def _list_expenses(
        self,
        period: ReportPeriod,
        expenses: List[Expense],
        wanted: Set[str],
        sort: Optional[str],
        reverse: bool,
    ) -> ExpenseList:
        """
        Choose and sort the period's expenses, which are those in all of its months.

        The wanted categories come from _match_categories, and none means all of them.
        Call it in the transaction that read the expenses.
        """
        first, last = period.first, period.last
        filtered = bool(wanted) or first is not None
        rows = [e for e in expenses if not wanted or e.category.casefold() in wanted]
        if first is not None:
            rows = [e for e in rows if e.date >= first]
        if last is not None:
            rows = [e for e in rows if e.date <= last]

        if sort is not None:
            rows.sort(key=SORT_KEYS[sort], reverse=reverse)
        elif reverse:
            rows.reverse()

        # Deposits are a monthly total with no date or category, so filters can't pick them
        deposited = 0 if filtered else sum(self.get_deposits(m) for m in period.months)
        return ExpenseList(rows, filtered, deposited, period.warnings)

    def set_salary(
        self, amount: float, year: Optional[str] = None, month: Optional[str] = None
    ) -> AmountChange:
        target = parse_month_start(year, month)
        amount = validate_amount(amount, allow_zero=True)

        key = month_key(target)
        with self.store.write_transaction():
            self._ensure_saved(target)
            old_salary = self.store.get_salary(key)
            self.store.set_salary(key, amount)
        return AmountChange(old_salary, amount, key)

    def view_salary(self, year: Optional[str] = None, month: Optional[str] = None) -> MonthSalary:
        target = parse_month_start(year, month)
        return MonthSalary(month_key(target), self.get_salary(target))

    def deposit(
        self,
        amount: float,
        year: Optional[str] = None,
        month: Optional[str] = None,
        form_token: Optional[str] = None,
    ) -> Deposit:
        """
        Add to the month's deposits and the balance. A negative amount takes a
        mistaken deposit back out, but never below what the month has deposited.
        """
        if not math.isfinite(amount):
            raise ExCalError("Amount must be a finite number")
        amount = math.copysign(validate_amount(abs(amount)), amount)
        target = parse_month_start(year, month)
        key = month_key(target)

        with self.store.write_transaction(form_token):
            old_total = self.store.get_deposits(key)
            new_total = round(old_total + amount, 2)
            if new_total < 0:
                raise ExCalError(
                    f"Can't take {format_money(-amount)} out of {key}'s deposits: "
                    f"only {format_money(old_total)} was deposited"
                )
            self._ensure_saved(target)
            self.store.set_deposits(key, new_total)
            self.piggy_bank.adjust(amount)
        return Deposit(key, amount, new_total)

    def set_deposits(
        self, amount: float, year: Optional[str] = None, month: Optional[str] = None
    ) -> AmountChange:
        """Overwrite the month's deposits, moving the balance by the difference."""
        target = parse_month_start(year, month)
        key = month_key(target)
        amount = validate_amount(amount, allow_zero=True)

        with self.store.write_transaction():
            old_total = self.store.get_deposits(key)
            self._ensure_saved(target)
            self.store.set_deposits(key, amount)
            self.piggy_bank.adjust(amount - old_total)
        return AmountChange(old_total, amount, key)

    def view_piggy_bank(self, month: Optional[str] = None) -> PiggyBankView:
        """
        Return the balance and a month's deposits, as they are at one moment.

        The month is given as YYYY-MM, and is the current one by default.
        """
        target = parse_month_key(month)
        with self.store.read_transaction():
            balance = self.piggy_bank.balance
            deposited = self.get_deposits(target)
        previous, following = shift_month(target, -1), shift_month(target, 1)
        return PiggyBankView(
            month=month_key(target),
            previous=previous and month_key(previous),
            next=following and month_key(following),
            balance=balance,
            deposited=deposited,
        )

    def view_summary(self, year: Optional[str] = None, month: Optional[str] = None) -> Summary:
        with self.store.read_transaction():
            period = self._period(year, month)
            months = period.months
            with warnings_kept(period.warnings):
                expenses = [e for m in months for e in self.get_expenses(m)]
                salary = sum(self.get_salary(m) for m in months)
                deposited = sum(self.get_deposits(m) for m in months)
                if not expenses and not salary and not deposited:
                    return Summary(period.label, warnings=period.warnings)

                # Only months that spend or deposit matter: they count against the other
                # months' salary
                no_salary = [
                    m for m in months
                    if (self.get_expenses(m) or self.get_deposits(m)) and not self.get_salary(m)
                ]
                if salary and no_salary:
                    period.warnings.append(missing_salary_warning(no_salary))
                return summarise(
                    period,
                    expenses,
                    salary,
                    deposited,
                    self.goals,
                    self.category_manager,
                    self.piggy_bank.balance,
                )

    def view_period_summary(self, period: str) -> SummaryView:
        """Return the summary of a month given as YYYY-MM, or a year given as YYYY."""
        target = parse_period_key(period)
        month = None if target.month is None else str(target.month)
        summary = self.view_summary(str(target.year), month)
        previous, following = target.shift(-1), target.shift(1)
        return SummaryView(
            period=target,
            previous=previous and previous.key,
            next=following and following.key,
            summary=summary,
        )

    # ── choosing what to report on ────────────────────────────────────────────

    def _period(self, year: Optional[str], month: Optional[str]) -> ReportPeriod:
        """Return the chosen month, or all of the year if it is given without a month."""
        if year is None or month is not None:
            return self._month_period(parse_month_start(year, month))

        number = parse_year(year)
        start, end = datetime(number, 1, 1), datetime(number, 12, 1)
        # Months still to come are expected to be missing, so only check up to now
        warnings = self._unsaved_month_warnings(start, min(end, datetime.now()))
        months = saved_months_between(start, end, self._saved_months())
        return ReportPeriod(str(number), months, warnings)

    def _month_period(self, month: datetime) -> ReportPeriod:
        if self.store.is_saved_month(month_key(month)):
            return ReportPeriod(month_key(month), [month], [])
        return ReportPeriod(month_key(month), [], missing_month_warnings([month]))

    def _date_range(self, from_date: Optional[str], to_date: Optional[str]) -> ReportPeriod:
        if from_date is None:
            raise ExCalError("--to needs a start date. Add --from")
        start = parse_datetime(from_date)
        end = None if to_date is None else parse_datetime(to_date)
        if end is not None and end < start:
            raise ExCalError("--from must not be after --to")

        warnings = self._unsaved_month_warnings(start, end or datetime.now())
        months = saved_months_between(start, end or datetime.max, self._saved_months())
        first = start.strftime("%Y-%m-%d")
        last = None if end is None else end.strftime("%Y-%m-%d")
        label = f"from {first}" if last is None else f"{first} to {last}"
        return ReportPeriod(label, months, warnings, first, last)

    def _unsaved_month_warnings(self, start: datetime, end: datetime) -> List[str]:
        saved = set(self._saved_months())
        return missing_month_warnings([m for m in months_between(start, end) if m not in saved])

    def _match_categories(self, names: List[str], expenses: List[Expense]) -> Set[str]:
        """
        Return the category names in a form that ignores case.

        Categories that are only used by the given expenses are accepted too, so
        that expenses can still be found after their category leaves the config.
        """
        known = self._known_categories(expenses)
        return {match_name(name, known).casefold() for name in names}

    def _known_categories(self, expenses: List[Expense]) -> List[str]:
        """The names in the config, then those that only the given expenses use."""
        known: Dict[str, str] = {}
        for name in [c.name for c in self.category_manager.categories] + [e.category for e in expenses]:
            known.setdefault(name.casefold(), name)
        return list(known.values())


@contextmanager
def open_tracker(config: Config) -> Iterator[ExpenseTracker]:
    """Open the config's database for one command or request, and close it afterwards."""
    with Store(config.database) as store:
        category_manager = CategoryManager(config)
        subscriptions_manager = SubscriptionsManager(store, category_manager)
        yield ExpenseTracker(config, store, subscriptions_manager, category_manager)
