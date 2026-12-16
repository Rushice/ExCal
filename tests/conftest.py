from datetime import datetime

import pytest

import datetime_parser
import expense_tracker
import periods
import reports
from category_manager import CategoryManager
from config import Config
from expense_tracker import ExpenseTracker
from subscriptions_manager import SubscriptionsManager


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
def fixed_now(monkeypatch):
    """Make today 2024-03-15."""

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 3, 15)

    for module in (datetime_parser, expense_tracker, periods, reports):
        monkeypatch.setattr(module, "datetime", FixedDatetime)
