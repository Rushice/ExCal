from datetime import datetime

import pytest

import datetime_parser
import expense_tracker
import periods
import reports
import storage
from category_manager import CategoryManager
from config import Config
from expense_tracker import ExpenseTracker
from subscriptions_manager import SubscriptionsManager


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "json_files: reads or writes data files directly because commands can't, such as "
        "for corrupt files, files from older versions or files ExCal didn't write",
    )


@pytest.fixture
def data_dir(tmp_path):
    path = tmp_path / "data"
    path.mkdir()
    return path


@pytest.fixture
def make_tracker(tmp_path, data_dir):
    """Build a tracker as a fresh run of the app would, sharing one data folder."""
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f"dataFolder = '{data_dir}'\n[categories]\nneeds = ['Food', 'Bills']\n"
    )

    def make():
        config = Config(str(config_path))
        categories = CategoryManager(config)
        return ExpenseTracker(config, SubscriptionsManager(config, categories), categories)

    return make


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
def break_saves(monkeypatch):
    """Make every save from now on fail with "disk full"."""

    def fail(*args):
        raise OSError("disk full")

    return lambda: monkeypatch.setattr(storage.os, "replace", fail)


@pytest.fixture
def fixed_now(monkeypatch):
    """Make today 2024-03-15."""

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 3, 15)

    for module in (datetime_parser, expense_tracker, periods, reports):
        monkeypatch.setattr(module, "datetime", FixedDatetime)
