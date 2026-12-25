"""The SQLite database that holds all of ExCal's data. No other module knows about SQL."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from errors import ExCalError
from expense import Expense

SCHEMA_VERSION = 1

SCHEMA = (
    # A row here means a saved month
    """
    CREATE TABLE months (
      month            TEXT PRIMARY KEY,           -- 'YYYY-MM'
      salary_cents     INTEGER NOT NULL DEFAULT 0,
      deposited_cents  INTEGER NOT NULL DEFAULT 0  -- running total of deposits
    )
    """,
    # AUTOINCREMENT stops the IDs of deleted rows from being reused
    """
    CREATE TABLE expenses (
      id               INTEGER PRIMARY KEY AUTOINCREMENT,
      month            TEXT NOT NULL REFERENCES months(month),
      date             TEXT NOT NULL,              -- 'YYYY-MM-DD'
      amount_cents     INTEGER NOT NULL,
      category         TEXT NOT NULL,
      description      TEXT NOT NULL,
      from_piggy_bank  INTEGER NOT NULL DEFAULT 0
    )
    """,
    "CREATE INDEX expenses_month ON expenses(month)",
    """
    CREATE TABLE subscriptions (
      id            INTEGER PRIMARY KEY AUTOINCREMENT,
      amount_cents  INTEGER NOT NULL,
      category      TEXT NOT NULL,
      description   TEXT NOT NULL,
      start_date    TEXT NOT NULL
    )
    """,
    # One row only: the stored balance
    """
    CREATE TABLE piggy_bank (
      id             INTEGER PRIMARY KEY CHECK (id = 1),
      balance_cents  INTEGER NOT NULL
    )
    """,
    "INSERT INTO piggy_bank (id, balance_cents) VALUES (1, 0)",
    f"PRAGMA user_version = {SCHEMA_VERSION}",
)

MAX_INTEGER = 2**63 - 1  # The largest SQLite can hold


class Store:
    """
    An open database, created if it doesn't exist yet.

    Months are given as YYYY-MM. Amounts are floats to the caller and whole cents in
    the database. Close it when done, or use it in a with statement.

    Commands that save must do all their checks and changes in one write_transaction.
    """

    def __init__(self, path: Path):
        self.path = path
        self.created = False  # Whether opening it created the database
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ExCalError(f"Could not create the folder for the database {path}: {e}") from e

        with self._errors_explained():
            # No isolation level, so that transactions only start and end where we say
            self._connection = sqlite3.connect(path, isolation_level=None)
        try:
            self._prepare()
        except BaseException:
            self.close()
            raise

    def _prepare(self) -> None:
        """Set up the connection, and the tables if the database is new."""
        self._execute("PRAGMA foreign_keys = ON")
        [(version,)] = self._execute("PRAGMA user_version")
        if version == 0:
            with self.write_transaction():
                for statement in SCHEMA:
                    self._execute(statement)
            self.created = True
        # Lets others read while one program saves
        self._execute("PRAGMA journal_mode = WAL")

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @contextmanager
    def write_transaction(self) -> Iterator[None]:
        """
        Save everything done in the block together, or nothing if it raises an error.

        The write lock is taken first, so no other program can change what the block
        has checked before it saves.
        """
        try:
            self._execute("BEGIN IMMEDIATE")
            yield
            self._execute("COMMIT")
        except BaseException:
            if self._connection.in_transaction:  # SQLite ends it itself after some errors
                self._execute("ROLLBACK")
            raise

    def _execute(self, sql: str, *values: object) -> List[tuple]:
        """Run a statement and return all its rows."""
        with self._errors_explained():
            return self._connection.execute(sql, values).fetchall()

    @contextmanager
    def _errors_explained(self) -> Iterator[None]:
        try:
            yield
        # Text typed in a broken encoding can't be stored, which isn't a SQLite error
        except (sqlite3.Error, UnicodeEncodeError) as e:
            raise ExCalError(f"Could not use the database {self.path}: {e}") from e

    # ── months ────────────────────────────────────────────────────────────────

    def get_saved_months(self) -> List[str]:
        """The saved months, in order."""
        return [month for (month,) in self._execute("SELECT month FROM months ORDER BY month")]

    def is_saved_month(self, month: str) -> bool:
        return bool(self._execute("SELECT 1 FROM months WHERE month = ?", month))

    def add_month(self, month: str) -> None:
        self._execute("INSERT INTO months (month) VALUES (?)", month)

    def get_salary(self, month: str) -> float:
        """The month's salary, or 0 if it isn't saved."""
        rows = self._execute("SELECT salary_cents FROM months WHERE month = ?", month)
        return _from_cents(rows[0][0]) if rows else 0

    def set_salary(self, month: str, amount: float) -> None:
        self._execute("UPDATE months SET salary_cents = ? WHERE month = ?", _to_cents(amount), month)

    def get_deposits(self, month: str) -> float:
        """The month's running total of deposits, or 0 if it isn't saved."""
        rows = self._execute("SELECT deposited_cents FROM months WHERE month = ?", month)
        return _from_cents(rows[0][0]) if rows else 0

    def set_deposits(self, month: str, amount: float) -> None:
        self._execute(
            "UPDATE months SET deposited_cents = ? WHERE month = ?", _to_cents(amount), month
        )

    # ── expenses ──────────────────────────────────────────────────────────────

    def get_expenses(self, month: str) -> List[Tuple[int, Expense]]:
        """The month's expenses with their IDs, in the order they were added."""
        rows = self._execute(
            "SELECT id, amount_cents, category, description, date, from_piggy_bank "
            "FROM expenses WHERE month = ? ORDER BY id",
            month,
        )
        return [(expense_id, _to_expense(*values)) for expense_id, *values in rows]

    def find_expense(self, expense_id: int) -> Optional[Expense]:
        if abs(expense_id) > MAX_INTEGER:
            return None
        rows = self._execute(
            "SELECT amount_cents, category, description, date, from_piggy_bank "
            "FROM expenses WHERE id = ?",
            expense_id,
        )
        return _to_expense(*rows[0]) if rows else None

    def add_expense(self, month: str, expense: Expense) -> None:
        """Add an expense to a month that is already saved."""
        self._execute(
            "INSERT INTO expenses (month, date, amount_cents, category, description, from_piggy_bank) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            month,
            expense.date,
            _to_cents(expense.amount),
            expense.category,
            expense.description,
            expense.from_piggy_bank,
        )

    def delete_expense(self, expense_id: int) -> None:
        self._execute("DELETE FROM expenses WHERE id = ?", expense_id)

    # ── subscriptions ─────────────────────────────────────────────────────────

    # A subscription is an Expense dated on its start date

    def get_subscriptions(self) -> List[Tuple[int, Expense]]:
        """The subscriptions with their IDs, in the order they were added."""
        rows = self._execute(
            "SELECT id, amount_cents, category, description, start_date "
            "FROM subscriptions ORDER BY id"
        )
        return [(subscription_id, _to_expense(*values)) for subscription_id, *values in rows]

    def find_subscription(self, subscription_id: int) -> Optional[Expense]:
        if abs(subscription_id) > MAX_INTEGER:
            return None
        rows = self._execute(
            "SELECT amount_cents, category, description, start_date "
            "FROM subscriptions WHERE id = ?",
            subscription_id,
        )
        return _to_expense(*rows[0]) if rows else None

    def add_subscription(self, subscription: Expense) -> None:
        self._execute(
            "INSERT INTO subscriptions (amount_cents, category, description, start_date) "
            "VALUES (?, ?, ?, ?)",
            _to_cents(subscription.amount),
            subscription.category,
            subscription.description,
            subscription.date,
        )

    def update_subscription(self, subscription_id: int, subscription: Expense) -> None:
        self._execute(
            "UPDATE subscriptions SET amount_cents = ?, category = ?, description = ?, "
            "start_date = ? WHERE id = ?",
            _to_cents(subscription.amount),
            subscription.category,
            subscription.description,
            subscription.date,
            subscription_id,
        )

    def delete_subscription(self, subscription_id: int) -> None:
        self._execute("DELETE FROM subscriptions WHERE id = ?", subscription_id)

    # ── piggy bank ────────────────────────────────────────────────────────────

    def get_balance(self) -> float:
        [(cents,)] = self._execute("SELECT balance_cents FROM piggy_bank")
        return _from_cents(cents)

    def set_balance(self, amount: float) -> None:
        self._execute("UPDATE piggy_bank SET balance_cents = ?", _to_cents(amount))


def _to_cents(amount: float) -> int:
    cents = amount * 100
    if abs(cents) > MAX_INTEGER:
        raise ExCalError("Amount is too large")
    return round(cents)


def _from_cents(cents: int) -> float:
    return cents / 100


def _to_expense(
    cents: int, category: str, description: str, date: str, from_piggy_bank: int = 0
) -> Expense:
    return Expense(_from_cents(cents), category, description, date, bool(from_piggy_bank))
