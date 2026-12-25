import shutil
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest

import datetime_parser
import expense_tracker
import periods
import reports
import store
from category_manager import CategoryManager
from config import Config
from expense_tracker import ExpenseTracker
from store import Store
from subscriptions_manager import SubscriptionsManager


@pytest.fixture
def database(tmp_path):
    """Where the tests' configs keep the database. Nothing is there yet."""
    return tmp_path / "excal.db"


@pytest.fixture
def version_1_database(database):
    """
    Put a database there that ExCal made when its tables were at version 1.

    January 2024 has a salary, deposits, expense 1 and piggy bank purchase 2. February has
    a salary and expense 3, added by subscription 1. Expense 4 and subscription 2 were deleted.
    """
    shutil.copyfile(Path(__file__).with_name("version_1.sqlite"), database)
    return database


@pytest.fixture
def make_tracker(tmp_path, database):
    """Build a tracker as a fresh run of the app would, sharing one database."""
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"database = '{database}'\n[categories]\nneeds = ['Food', 'Bills']\n"
    )

    stores = []

    def make():
        config = Config(str(config_path))
        store = Store(config.database)
        stores.append(store)
        categories = CategoryManager(config)
        return ExpenseTracker(config, store, SubscriptionsManager(store, categories), categories)

    yield make
    for store in stores:
        store.close()


@pytest.fixture
def tracker(make_tracker):
    return make_tracker()


@pytest.fixture
def month_is_saved(make_tracker):
    """Tell whether a fresh run finds the month saved. The default is this month."""

    def check(year=None, month=None):
        warnings = make_tracker().view_all_expenses(year, month).warnings
        assert all("No saved data" in warning for warning in warnings)
        return not warnings

    return check


@pytest.fixture
def break_saves(database):
    """Make the database refuse every change from now on, or those to one table, with "disk full"."""

    def refuse(*tables):
        with closing(sqlite3.connect(database)) as connection:
            for table in tables or ("months", "expenses", "subscriptions", "piggy_bank"):
                for action in ("INSERT", "UPDATE", "DELETE"):
                    connection.execute(
                        f"CREATE TRIGGER refuse_{action}_{table} BEFORE {action} ON {table} "
                        "BEGIN SELECT RAISE(ABORT, 'disk full'); END"
                    )

    return refuse


@pytest.fixture
def fixed_now(monkeypatch):
    """Make today 2024-03-15."""

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 3, 15)

    for module in (datetime_parser, expense_tracker, periods, reports, store):
        monkeypatch.setattr(module, "datetime", FixedDatetime)
