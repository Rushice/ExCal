"""Adding an expense from the web app's month page."""

import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

import store
from conftest import read_form, visible_text

pytestmark = pytest.mark.usefixtures("fixed_now")

FORM = "add-expense"
LUNCH = {"amount": "12.50", "category": "Food", "description": "Lunch", "date": "2024-03-04"}


@pytest.fixture
def add(client, submit):
    """Open a page and add an expense from its form."""

    def send(address="/", **typed):
        return submit(client.get(address).text, FORM, **(LUNCH | typed))

    return send


@pytest.fixture
def saved(make_tracker):
    """The descriptions and amounts that a fresh run finds in a month."""

    def read(month="2024-03"):
        return [(e.description, e.amount) for e in make_tracker().view_month(month).expenses.rows]

    return read


def new_form(response):
    return read_form(response.text, FORM)[2]


# ── the form ──────────────────────────────────────────────────────────────────


def test_adding_an_expense_saves_it_and_shows_the_new_list_and_totals(add, make_tracker):
    response = add()
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Added $12.50 to Food on 2024-03-04" in text
    assert "Total Expenses $12.50" in text and "4 Mar" in text
    [expense] = make_tracker().view_month("2024-03").expenses.rows
    assert (expense.amount, expense.category, expense.description, expense.date) == (
        12.5, "Food", "Lunch", "2024-03-04"
    )
    assert expense.is_budgeted


def test_paying_from_the_piggy_bank(tracker, add, make_tracker):
    tracker.piggy_bank.set_balance(100)
    text = visible_text(add(from_piggy_bank="true").text)
    assert "paid from the piggy bank" in text and "Budgeted $0.00" in text
    assert make_tracker().piggy_bank.balance == 87.5


def test_the_form_has_the_categories_by_budget_bracket(client, tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(path.read_text() + "savings = ['Funds']\nwants = ['Treats']\n")
    page = client.get("/").text
    form = visible_text(page[page.index(f'id="{FORM}"') : page.index('id="month-expenses"')])
    places = [form.index(word) for word in ("needs", "Food", "Bills", "wants", "Treats", "savings", "Funds")]
    assert places == sorted(places)


def test_a_saved_form_comes_back_empty_with_a_new_token(client, submit):
    page = client.get("/").text
    old = read_form(page, FORM)[2]
    new = new_form(submit(page, FORM, **LUNCH))
    assert new.pop("token") != old.pop("token")
    assert new == old and not any(new.values())


def test_the_list_keeps_its_filter_and_sorting(tracker, add):
    tracker.add_expense(900, "Bills", "Rent")
    tracker.add_expense(20, "Food", "Feast")
    response = add("/?category=Food&sort=amount&reverse=true", amount="15")
    text = visible_text(response.text)
    assert "Showing Food by amount, reversed" in text
    assert text.index("Feast") < text.index("Lunch") and "Rent" not in text
    assert "Total Expenses $35.00" in text
    # The form that comes back keeps them for the next one
    assert "category=Food&sort=amount&reverse=true" in read_form(response.text, FORM)[1]


def test_a_filter_that_stopped_working_does_not_hide_a_save(client, submit, saved, tmp_path):
    page = client.get("/?category=Bills").text
    path = tmp_path / "config.toml"
    path.write_text(path.read_text().replace("'Bills'", "'Rent'"))
    response = submit(page, FORM, **LUNCH)
    assert response.status_code == 200
    assert "✓ Added $12.50" in response.text and "Lunch" in response.text
    assert saved() == [("Lunch", 12.5)]


def test_an_expense_for_another_month_says_where_it_went(tracker, add, saved):
    tracker.add_expense(5, "Food", "Tea")
    text = visible_text(add(date="2024-02-10").text)
    assert "It went to February 2024" in text
    assert "Total Expenses $5.00" in text
    assert saved("2024-02") == [("Lunch", 12.5)]
    assert "It went to" not in visible_text(add().text)


def test_the_list_that_comes_back_is_for_the_month_on_the_page(add):
    text = visible_text(add("/month/2024-01", date="2024-01-31").text)
    assert "Total Expenses $12.50" in text and "It went to" not in text


def test_the_first_expense_saves_the_month_with_its_subscriptions(tracker, add, saved):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    text = visible_text(add().text)
    assert "Gym" in text and "isn't saved yet" not in text
    assert saved() == [("Gym", 98), ("Lunch", 12.5)]


# ── refused and failed changes ────────────────────────────────────────────────


@pytest.mark.parametrize(
    "typed, message",
    [
        ({"amount": "abc"}, "Invalid amount 'abc'. Use a number, such as 12.50"),
        ({"amount": ""}, "Invalid amount ''"),
        ({"amount": "12,50"}, "Invalid amount '12,50'"),
        ({"amount": "nan"}, "Amount must be a finite number"),
        ({"amount": "-3"}, "Amount must be at least 0.01"),
        ({"date": ""}, "Invalid date ''"),
        ({"date": None}, "Invalid date ''"),
        ({"date": "2024-02-30"}, "Invalid date '2024-02-30'"),
        ({"category": None}, "Category"),
        ({"category": "Fod"}, "Did you mean Food?"),
        ({"from_piggy_bank": "true"}, "there is only $0.00 in the piggy bank"),
    ],
)
def test_a_refused_expense_keeps_what_was_typed(client, submit, month_is_saved, typed, message):
    page = client.get("/").text
    response = submit(page, FORM, **(LUNCH | {"description": '<b>"Mom\'s"</b>'} | typed))
    assert response.status_code == 422
    assert message in visible_text(response.text)
    assert "<b>" not in response.text
    fields = new_form(response)
    assert fields["description"] == '<b>"Mom\'s"</b>'
    assert fields["amount"] == typed.get("amount", "12.50")
    assert fields["date"] == (typed.get("date", "2024-03-04") or "")
    assert fields.get("category") == ("Food" if "category" not in typed else None)
    assert fields.get("from_piggy_bank") == typed.get("from_piggy_bank")
    assert not month_is_saved()
    # It is the same form, so once corrected it still saves once
    assert fields["token"] == read_form(page, FORM)[2]["token"]
    assert submit(response.text, FORM, **LUNCH, from_piggy_bank=None).status_code == 200


def test_a_busy_database_says_so_beside_the_form(tracker, client, submit, saved, database, monkeypatch):
    page = client.get("/").text
    monkeypatch.setattr(store, "BUSY_TIMEOUT", 0.05)
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        response = submit(page, FORM, **LUNCH)
    assert response.status_code == 503
    assert f"The database {database} is busy" in visible_text(response.text)
    assert new_form(response)["description"] == "Lunch"
    assert submit(response.text, FORM).status_code == 200
    assert saved() == [("Lunch", 12.5)]


def test_a_form_that_cannot_be_shown_again_gets_only_the_message(client, submit, tmp_path):
    page = client.get("/").text
    (tmp_path / "config.toml").write_text("database = ''")
    response = submit(page, FORM, **LUNCH)
    assert response.status_code == 500
    assert visible_text(response.text).startswith("database must be set")
    # The page puts it beside the form, and leaves what was typed alone
    assert response.headers["hx-retarget"] == "find .messages"


@pytest.mark.parametrize(
    "address", ["/expenses", "/expenses?month=2024-13", "/expenses?month=2024-03&reverse=maybe"]
)
def test_an_address_without_a_usable_month_changes_nothing(client, address, month_is_saved):
    token = read_form(client.get("/").text, FORM)[2]["token"]
    assert client.post(address, data=LUNCH | {"token": token}).status_code == 400
    assert not month_is_saved()


def test_a_change_from_another_site_saves_nothing(client, submit, month_is_saved):
    page = client.get("/").text
    client.headers["Origin"] = "http://evil.example"
    assert submit(page, FORM, **LUNCH).status_code == 403
    assert not month_is_saved()


# ── saving once ───────────────────────────────────────────────────────────────


def test_sending_a_form_again_saves_once_and_shows_what_was_saved(client, submit, saved):
    page = client.get("/").text
    submit(page, FORM, **LUNCH)
    response = submit(page, FORM, **(LUNCH | {"amount": "99", "description": "Banquet"}))
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "This form was already saved" in text
    assert "Total Expenses $12.50" in text and "Lunch" in text
    assert "99" not in text and "Banquet" not in response.text
    assert saved() == [("Lunch", 12.5)]
    # The form that comes back is a new one
    submit(response.text, FORM, **LUNCH)
    assert len(saved()) == 2


@pytest.mark.parametrize("typed", [{"amount": "abc"}, {"category": "Fod"}, {"date": ""}])
def test_a_form_already_saved_says_so_even_if_it_is_now_invalid(client, submit, saved, typed):
    page = client.get("/").text
    submit(page, FORM, **LUNCH)
    response = submit(page, FORM, **(LUNCH | typed))
    assert response.status_code == 200 and "already saved" in response.text
    assert saved() == [("Lunch", 12.5)]


def test_two_forms_save_two_identical_expenses(add, saved):
    add()
    add()
    assert saved() == [("Lunch", 12.5)] * 2


def test_a_form_can_be_sent_again_after_a_failed_save(
    tracker, client, submit, saved, break_saves, repair_saves
):
    page = client.get("/").text
    break_saves("expenses")
    response = submit(page, FORM, **LUNCH)
    assert response.status_code == 500 and "disk full" in response.text
    assert new_form(response)["description"] == "Lunch"
    assert saved() == []
    repair_saves()
    assert "✓ Added" in submit(page, FORM, **LUNCH).text
    assert saved() == [("Lunch", 12.5)]


@pytest.mark.parametrize("token", [None, "", "short", "x" * 1000])
def test_a_form_without_a_usable_token_saves_nothing(add, month_is_saved, token):
    response = add(token=token)
    assert response.status_code == 400 and "token" in response.text
    assert not month_is_saved()


@pytest.mark.parametrize("day, times_saved", [(20, 1), (1, 2)])
def test_used_tokens_are_forgotten_after_30_days(
    client, submit, add, saved, monkeypatch, day, times_saved
):
    page = client.get("/").text

    class February(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 2, day)

    with monkeypatch.context() as patch:
        patch.setattr(store, "datetime", February)
        submit(page, FORM, **LUNCH)
    add(description="Tea")  # Recording its token is what deletes the old one
    submit(page, FORM, **LUNCH)
    assert saved().count(("Lunch", 12.5)) == times_saved
