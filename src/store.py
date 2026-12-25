"""The SQLite database that holds all of ExCal's data. No other module knows about SQL."""

import os
import shutil
import sqlite3
import time
from contextlib import closing, contextmanager, suppress
from datetime import datetime, timedelta
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator, List, Optional
from urllib.parse import quote

from errors import AlreadySavedError, DatabaseBusyError, DatabaseError, ExCalError
from expense import Expense

# The steps that make the tables, from an empty database to version 1, then to version 2 and so
# on. Never change a step that has been released: add another, and its version's tables below
STEPS = (
    (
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
    ),
    (
        # The web forms already saved, so that sending one again doesn't save it twice
        """
        CREATE TABLE used_form_tokens (
          token    TEXT PRIMARY KEY,
          used_at  TEXT NOT NULL
        )
        """,
    ),
)

SCHEMA_VERSION = len(STEPS)

# The tables that a database must have, for each version
TABLES = {
    1: {"months", "expenses", "subscriptions", "piggy_bank"},
    2: {"months", "expenses", "subscriptions", "piggy_bank", "used_form_tokens"},
}

BUSY_TIMEOUT = 5  # Seconds to wait for another program to finish saving

FORM_TOKENS_KEPT = timedelta(days=30)

MAX_INTEGER = 2**63 - 1  # The largest SQLite can hold

# A subscription is an Expense dated on its start date
SELECT_EXPENSES = (
    "SELECT id, amount_cents, category, description, date, from_piggy_bank FROM expenses"
)
SELECT_SUBSCRIPTIONS = (
    "SELECT id, amount_cents, category, description, start_date FROM subscriptions"
)


class Store:
    """
    An open database, created if it doesn't exist yet and upgraded if it is an older version.

    Months are given as YYYY-MM. Amounts are floats to the caller and whole cents in
    the database. Close it when done, or use it in a with statement.

    Commands that save must do all their checks and changes in one write_transaction.
    Those that only read, but more than once, must do it in one read_transaction.
    """

    def __init__(self, path: Path):
        self.path = path
        self.created = False  # Whether opening it created the database
        self.backup: Optional[Path] = None  # The copy made if opening it upgraded the database
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise DatabaseError(f"Could not create the folder for the database {path}: {e}") from e

        version = self._check_version()
        with self._errors_explained():
            # No isolation level, so that transactions only start and end where we say
            self._connection = sqlite3.connect(
                path, timeout=BUSY_TIMEOUT, isolation_level=None
            )
        try:
            self._prepare(version)
        except BaseException:
            self.close()
            raise

    def _prepare(self, version: int) -> None:
        """Set up the connection, and the tables if the database is new or an older version."""
        self._execute("PRAGMA foreign_keys = ON")
        self._turn_on_wal()
        if version < SCHEMA_VERSION:
            self._upgrade()

    def _upgrade(self) -> None:
        """
        Run the steps that the database still needs, all together or not at all.

        One that already has data is copied first.
        """
        backup = None
        try:
            with self.write_transaction():
                # Another program may have just done it
                with self._errors_explained():
                    version = self._check_tables(self._connection)
                if version == SCHEMA_VERSION:
                    return
                if version > 0:
                    # The write lock stops others from saving between the copy and the steps
                    backup = self._back_up(version)
                for step in STEPS[version:]:
                    for statement in step:
                        self._execute(statement)
                self._execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        except BaseException as e:
            if backup is None:
                raise
            # The database is as it was, so don't leave a copy for every failed try
            _delete_backup(backup)
            if not isinstance(e, ExCalError):
                raise
            raise DatabaseError(
                f"Could not upgrade the database {self.path}, so it was left as it was: "
                f"{e.__cause__ or e}"
            ) from e
        self.created = version == 0
        self.backup = backup

    def _back_up(self, version: int) -> Path:
        """Copy the database as last saved to a new file beside it, and return the file's path."""
        path = self.path.resolve()
        try:
            backup = _create_backup_file(path, version)
            try:
                copy_database(path, backup)
            except BaseException:
                _delete_backup(backup)
                raise
        except (DatabaseError, OSError) as e:
            raise DatabaseError(
                f"Could not copy the database {self.path} before upgrading it, "
                f"so it was not upgraded: {e}"
            ) from e
        return backup

    def _turn_on_wal(self) -> None:
        """Let others read while one program saves. The database stays this way once it is set."""
        deadline = time.monotonic() + BUSY_TIMEOUT
        with self._errors_explained():
            while True:
                try:
                    self._connection.execute("PRAGMA journal_mode = WAL")
                    return
                except sqlite3.Error as e:
                    # SQLite doesn't always wait for other programs here, so do it ourselves
                    if not _is_busy(e) or time.monotonic() >= deadline:
                        raise
                time.sleep(0.01)

    def _check_version(self) -> int:
        """
        Find the database's version, or 0 if it has no tables yet. Refuse one that ExCal can't use.

        This leaves the database's files as they are, including any -wal or -journal file.
        Normally SQLite may move changes from those into the main file, or delete them, as
        soon as it reads or closes a database, even if it isn't ExCal's.
        """
        if not self.path.exists():
            return 0
        path = self.path.resolve()  # SQLite looks for the other files beside the real one
        journal, wal = (path.with_name(path.name + suffix) for suffix in ("-journal", "-wal"))
        with self._errors_explained():
            while True:
                # Without those files there is nothing to move, and only a connection that
                # can write tidies up the ones it adds
                mode = "ro" if journal.exists() or wal.exists() else "rw"
                try:
                    return self._check_file(path, mode)
                except sqlite3.Error as e:
                    if getattr(e, "sqlite_errorcode", 0) != sqlite3.SQLITE_READONLY_ROLLBACK:
                        raise
                # A program stopped partway through saving. SQLite has to undo that before it
                # can read the database, so let it do so in a copy
                with TemporaryDirectory() as folder:
                    copy = Path(folder) / path.name
                    try:
                        # The journal goes first, so that it can still undo everything in the
                        # copy if another program undoes it in the original meanwhile
                        for file in (journal, wal, path):
                            if file != wal or wal.exists():
                                shutil.copyfile(file, copy.with_name(file.name))
                    except FileNotFoundError:
                        continue  # Another program has just finished with one of them
                    return self._check_file(copy, "rw")

    def _check_file(self, path: Path, mode: str) -> int:
        with closing(sqlite3.connect(_to_uri(path, mode), timeout=BUSY_TIMEOUT, uri=True)) as file:
            file.execute("BEGIN")  # So that another program can't change the tables partway
            return self._check_tables(file)

    def _check_tables(self, connection: sqlite3.Connection) -> int:
        """Do the check itself. Call it in a transaction."""
        [(version,)] = connection.execute("PRAGMA user_version")
        if version > SCHEMA_VERSION:
            raise DatabaseError(
                f"The database {self.path} is from a newer version of ExCal. Update ExCal to use it"
            )
        names = {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}
        if version < 1 and not names:
            return 0
        if version < 1 or not TABLES[version] <= names:
            raise DatabaseError(
                f"The database {self.path} belongs to another program. "
                "Check the database path in your config"
            )
        return version

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @contextmanager
    def read_transaction(self) -> Iterator[None]:
        """
        Make everything read in the block come from one moment, whatever is saved meanwhile.

        Transactions can't be nested.
        """
        with self._transaction("BEGIN"):
            yield

    @contextmanager
    def write_transaction(self, form_token: Optional[str] = None) -> Iterator[None]:
        """
        Save everything done in the block together, or nothing if it raises an error.

        The write lock is taken first, so no other program can change what the block
        has checked before it saves. Transactions can't be nested.

        A form's one-time token is recorded with the changes, so it can still be used if they
        fail. If it was recorded before, this raises AlreadySavedError without running the block.
        """
        with self._transaction("BEGIN IMMEDIATE"):
            if form_token is not None:
                self._use_form_token(form_token)
            yield

    @contextmanager
    def _transaction(self, begin: str) -> Iterator[None]:
        try:
            self._execute(begin)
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
        except (sqlite3.Error, UnicodeEncodeError, OSError) as e:
            if _is_busy(e):
                raise DatabaseBusyError(
                    f"The database {self.path} is busy: another program is using it. "
                    "Nothing was saved. Try again in a moment"
                ) from e
            raise DatabaseError(f"Could not use the database {self.path}: {e}") from e

    # ── one-time form tokens ──────────────────────────────────────────────────

    def check_form_token(self, token: str) -> None:
        """Raise AlreadySavedError if a form with this token was saved."""
        if self._execute("SELECT 1 FROM used_form_tokens WHERE token = ?", token):
            raise AlreadySavedError(
                "This form was already saved, so it wasn't saved again. "
                "If you changed it since then, those changes weren't saved"
            )

    def _use_form_token(self, token: str) -> None:
        self.check_form_token(token)
        now = datetime.now()
        self._execute(
            "INSERT INTO used_form_tokens (token, used_at) VALUES (?, ?)",
            token,
            now.isoformat(timespec="seconds"),
        )
        self._execute(
            "DELETE FROM used_form_tokens WHERE used_at < ?",
            (now - FORM_TOKENS_KEPT).isoformat(timespec="seconds"),
        )

    def _find(self, select: str, row_id: int) -> Optional[Expense]:
        if abs(row_id) > MAX_INTEGER:
            return None
        rows = self._execute(f"{select} WHERE id = ?", row_id)
        return _to_expense(*rows[0]) if rows else None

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

    def get_expenses(self, month: str) -> List[Expense]:
        """The month's expenses, in the order they were added."""
        rows = self._execute(f"{SELECT_EXPENSES} WHERE month = ? ORDER BY id", month)
        return [_to_expense(*row) for row in rows]

    def find_expense(self, expense_id: int) -> Optional[Expense]:
        return self._find(SELECT_EXPENSES, expense_id)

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

    def update_expense(self, month: str, expense: Expense) -> None:
        """Overwrite the saved expense that has this ID, moving it to a month that is already saved."""
        self._execute(
            "UPDATE expenses SET month = ?, date = ?, amount_cents = ?, category = ?, "
            "description = ? WHERE id = ?",
            month,
            expense.date,
            _to_cents(expense.amount),
            expense.category,
            expense.description,
            expense.id,
        )

    def delete_expense(self, expense_id: int) -> None:
        self._execute("DELETE FROM expenses WHERE id = ?", expense_id)

    # ── subscriptions ─────────────────────────────────────────────────────────

    def get_subscriptions(self) -> List[Expense]:
        """The subscriptions, in the order they were added."""
        return [_to_expense(*row) for row in self._execute(f"{SELECT_SUBSCRIPTIONS} ORDER BY id")]

    def find_subscription(self, subscription_id: int) -> Optional[Expense]:
        return self._find(SELECT_SUBSCRIPTIONS, subscription_id)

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


def copy_database(path: Path, copy: Path) -> None:
    """
    Fill an empty file with a copy of the database as last saved, even while it is in use.

    The errors only give the reason, for the caller to say what it was doing.
    """
    try:
        # Copying through SQLite includes the changes still in the -wal file. It can't copy
        # from a connection that holds the write lock, so this always opens another
        with (
            closing(sqlite3.connect(_to_uri(path.resolve(), "rw"), uri=True)) as source,
            closing(sqlite3.connect(_to_uri(copy.resolve(), "rw"), uri=True)) as target,
        ):
            source.backup(target)
            target.execute("PRAGMA journal_mode = DELETE")  # So that the copy is a single file
    except sqlite3.Error as e:
        raise DatabaseError(str(e)) from e


def check_copy(copy: Path) -> None:
    """Raise a DatabaseError with the reason if this isn't a whole ExCal database."""
    try:
        # Immutable, so that SQLite puts no files of its own beside it
        uri = f"{_to_uri(copy.resolve(), 'ro')}&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            [(result,)] = connection.execute("PRAGMA integrity_check(1)")
            # An empty file passes the check above
            connection.execute("SELECT 1 FROM expenses LIMIT 1")
    except sqlite3.Error as e:
        raise DatabaseError(str(e)) from e
    if result != "ok":
        raise DatabaseError(result)


def _create_backup_file(database: Path, version: int) -> Path:
    """Create an empty file, with a name that isn't in use, for a copy of the database."""
    # Git ignores names ending in .db, whatever the database itself is called
    name = f"{database.stem}-v{version}-{datetime.now():%Y-%m-%d}"
    for number in count(1):
        path = database.with_name(f"{name}-{number}.db" if number > 1 else f"{name}.db")
        # SQLite would take files left beside an earlier copy as part of this one
        if any(path.with_name(path.name + suffix).exists() for suffix in ("-journal", "-wal")):
            continue
        try:
            path.open("x").close()
        except FileExistsError:
            continue
        try:
            shutil.copymode(database, path)  # It is just as private
        except BaseException:
            _delete_backup(path)
            raise
        return path


def _delete_backup(path: Path) -> None:
    # SQLite can leave its journal behind if the disk fails. There was none before the copy
    for file in (path, path.with_name(f"{path.name}-journal")):
        with suppress(OSError):  # The error that led here matters more
            file.unlink()


def _to_uri(path: Path, mode: str) -> str:
    # Path.as_uri() gives network paths on Windows a form that SQLite refuses
    location = quote(os.fsencode(path.as_posix().removeprefix("/")))
    return f"file:///{location}?mode={mode}"


def _is_busy(error: Exception) -> bool:
    # The low byte is the kind of error. The rest only adds detail
    return getattr(error, "sqlite_errorcode", 0) & 0xFF == sqlite3.SQLITE_BUSY


def _to_cents(amount: float) -> int:
    cents = amount * 100
    if abs(cents) > MAX_INTEGER:
        raise ExCalError("Amount is too large")
    return round(cents)


def _from_cents(cents: int) -> float:
    return cents / 100


def _to_expense(
    row_id: int, cents: int, category: str, description: str, date: str, from_piggy_bank: int = 0
) -> Expense:
    return Expense(_from_cents(cents), category, description, date, bool(from_piggy_bank), row_id)
