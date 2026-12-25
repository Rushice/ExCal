import re
import shutil
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

import pytest

import backups
import config as config_module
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
def repair_saves(database):
    """Undo break_saves."""

    def repair():
        with closing(sqlite3.connect(database)) as connection:
            triggers = connection.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
            for (name,) in triggers.fetchall():
                connection.execute(f"DROP TRIGGER {name}")

    return repair


@pytest.fixture
def busy_database(database, monkeypatch):
    """In a with block, make another program keep the database busy for longer than ExCal waits."""

    @contextmanager
    def busy():
        with monkeypatch.context() as patch, closing(
            sqlite3.connect(database, isolation_level=None)
        ) as other:
            patch.setattr(store, "BUSY_TIMEOUT", 0.05)
            other.execute("BEGIN IMMEDIATE")
            yield

    return busy


@pytest.fixture
def rename_category(tmp_path):
    """Replace a category in the config, without changing what is saved in it."""

    def rename(old, new):
        path = tmp_path / "config.toml"
        path.write_text(path.read_text().replace(f"'{old}'", f"'{new}'"))

    return rename


@pytest.fixture
def client(make_tracker, tmp_path, monkeypatch):
    """Sends HTTP requests to the web app, which uses the same config and database as make_tracker."""
    # Only imported by tests that need it, as it is slow
    from fastapi.testclient import TestClient

    from web.app import create_app

    monkeypatch.setattr(config_module, "app_folder", lambda: tmp_path)
    return TestClient(
        create_app(),
        base_url="http://localhost",
        headers={"Origin": "http://localhost"},
        follow_redirects=False,
    )


@pytest.fixture
def read_page(client):
    """Request a page, check its status, and return its text as a reader would see it."""

    def read(address, status=200):
        response = client.get(address)
        assert response.status_code == status, response.text
        assert response.headers["content-type"] == "text/html; charset=utf-8"
        return visible_text(response.text)

    return read


@pytest.fixture
def submit(client):
    """
    Fill in one of a page's forms, found by its id, and send it as htmx would.

    Fields that aren't given are sent as the page has them. None leaves a field out.
    """

    def send(html, form_id, **typed):
        method, address, fields = read_form(html, form_id)
        fields = {name: value for name, value in (fields | typed).items() if value is not None}
        return client.request(method, address, data=fields, headers={"HX-Request": "true"})

    return send


def read_form(html, form_id):
    """The method and address that a form is sent with, and what its fields hold."""
    found = []
    fields = {}

    class Reader(HTMLParser):
        inside = False
        select = None

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "form":
                self.inside = attrs.get("id") == form_id
                if self.inside:
                    [method] = {"hx-post", "hx-put", "hx-patch", "hx-delete"} & attrs.keys()
                    found.append((method.removeprefix("hx-").upper(), attrs[method]))
            elif tag == "input" and self.inside:
                is_choice = attrs.get("type") in ("checkbox", "radio")
                if not is_choice or "checked" in attrs:
                    fields[attrs["name"]] = attrs.get("value", "")
            elif tag == "select" and self.inside:
                self.select = attrs["name"]
            elif tag == "option" and self.inside:
                # Without a selected option, a browser sends the first one
                if "selected" in attrs or self.select not in fields:
                    fields[self.select] = attrs["value"]

        def handle_endtag(self, tag):
            if tag == "form":
                self.inside = False

    Reader().feed(html)
    [(method, address)] = found
    return method, address, fields


def visible_text(html):
    """The page's text on one line, without its tags, title, scripts or styles."""
    words = []
    hidden = []

    class Reader(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag in ("title", "script", "style", "template"):
                hidden.append(tag)

        def handle_endtag(self, tag):
            if hidden and hidden[-1] == tag:
                hidden.pop()

        def handle_data(self, data):
            if not hidden:
                words.append(data)

    Reader().feed(html)
    return re.sub(r"\s+", " ", " ".join(words)).strip()


@pytest.fixture
def read_tags(client):
    """Request a page, and return the attributes of each of its tags of one kind."""

    def read(address, wanted):
        tags = []

        class Reader(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == wanted:
                    tags.append(dict(attrs))

        Reader().feed(client.get(address).text)
        return tags

    return read


@pytest.fixture
def fixed_now(monkeypatch):
    """Make today 2024-03-15."""

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 3, 15, tzinfo=tz)

    for module in (backups, datetime_parser, expense_tracker, periods, reports, store):
        monkeypatch.setattr(module, "datetime", FixedDatetime)
