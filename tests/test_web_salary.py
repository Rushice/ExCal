"""Setting a month's salary from the web app's month and summary pages."""

import sqlite3
from contextlib import closing

import pytest

import store
from conftest import read_form, visible_text

pytestmark = pytest.mark.usefixtures("fixed_now")

FORM = "set-salary"
PAGES = ["/month/2024-02", "/summary/2024-02"]


@pytest.fixture
def salary(make_tracker):
    """The salary that a fresh run finds in February."""
    return lambda: make_tracker().view_salary("2024", "2").amount


@pytest.mark.parametrize("page", PAGES)
def test_setting_the_salary_saves_it_and_empties_the_form(client, submit, salary, page):
    response = submit(client.get(page).text, FORM, amount="4000.50")
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Salary set from $0.00 to $4,000.50 for 2024-02" in text
    assert "Salary $4,000.50" in text
    assert read_form(response.text, FORM)[2] == {"amount": ""}
    assert salary() == 4000.5
    # The form that comes back works too, and 0 is allowed
    text = visible_text(submit(response.text, FORM, amount="0").text)
    assert "✓ Salary set from $4,000.50 to $0.00" in text
    assert salary() == 0


def test_the_month_page_keeps_its_filter_and_sorting(tracker, client, submit):
    tracker.add_expense(900, "Bills", "Rent")
    tracker.add_expense(20, "Food", "Feast")
    page = client.get("/?category=Food&sort=amount&reverse=true").text
    for _ in range(2):  # The form that comes back keeps them for the next one
        page = submit(page, FORM, amount="4000").text
        text = visible_text(page)
        assert "Showing Food by amount, reversed" in text
        assert "Feast" in text and "Rent" not in text


def test_the_summary_compares_the_expenses_with_the_new_salary(tracker, client, submit):
    tracker.add_expense(1500, "Bills", "Rent", "2024-02-01")
    text = visible_text(submit(client.get("/summary/2024-02").text, FORM, amount="4000").text)
    assert "Remaining Budget $2,500.00" in text
    assert "Needs Goal 50%: $500.00 left $1,500.00 37.5%" in text
    # The list belongs to the month page
    assert "Rent" not in text


def test_a_year_has_no_salary_to_set(client):
    assert FORM not in client.get("/summary/2024").text


@pytest.mark.parametrize("page", PAGES)
def test_setting_the_salary_saves_the_month_with_its_subscriptions(
    tracker, client, submit, month_is_saved, page
):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    text = visible_text(submit(client.get(page).text, FORM, amount="4000").text)
    assert "$98.00" in text and "No saved data" not in text
    assert month_is_saved("2024", "2")


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize(
    "typed, message",
    [
        ("abc", "Invalid amount 'abc'. Use a number, such as 12.50"),
        ("", "Invalid amount ''"),
        ("-1", "Amount must be 0 or more"),
        ("nan", "Amount must be a finite number"),
        ("1e30", "Amount is too large"),
        ("<b>\"4'000\"</b>", "Invalid amount"),
    ],
)
def test_a_refused_salary_keeps_what_was_typed(client, submit, month_is_saved, page, typed, message):
    response = submit(client.get(page).text, FORM, amount=typed)
    assert response.status_code == 422
    assert message in visible_text(response.text) and "<b>" not in response.text
    assert read_form(response.text, FORM)[2] == {"amount": typed}
    assert not month_is_saved("2024", "2")
    assert "Salary $4,000.00" in visible_text(submit(response.text, FORM, amount="4000").text)


def test_a_salary_can_be_sent_again_after_a_failed_save(
    tracker, client, submit, salary, database, break_saves, repair_saves, monkeypatch
):
    page = client.get(PAGES[0]).text
    break_saves()
    response = submit(page, FORM, amount="4000")
    assert response.status_code == 500 and "disk full" in response.text
    repair_saves()

    monkeypatch.setattr(store, "BUSY_TIMEOUT", 0.05)
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        response = submit(response.text, FORM)
    assert response.status_code == 503 and "is busy" in response.text
    assert salary() == 0

    for _ in range(2):
        assert submit(response.text, FORM).status_code == 200
    assert salary() == 4000


@pytest.mark.parametrize(
    "address, status",
    [("/months/2024-13/salary", 422), ("/months/2024-02/salary?page=year", 400)],
)
def test_an_unusable_address_changes_nothing(client, month_is_saved, address, status):
    assert client.put(address, data={"amount": "4000"}).status_code == status
    assert not month_is_saved("2024", "2")


@pytest.mark.parametrize("page", PAGES)
def test_a_salary_from_another_site_is_refused(client, submit, month_is_saved, page):
    html = client.get(page).text
    client.headers["Origin"] = "http://evil.example"
    assert submit(html, FORM, amount="4000").status_code == 403
    assert not month_is_saved("2024", "2")
