"""Editing and deleting expenses from the web app's month page."""

import pytest

from conftest import read_form, visible_text

pytestmark = pytest.mark.usefixtures("fixed_now")


@pytest.fixture
def lunch(tracker):
    """Save an expense and return its ID."""
    tracker.add_expense(12.5, "Food", "Lunch", "2024-03-04")
    [expense] = tracker.view_month("2024-03").expenses.rows
    return expense.id


@pytest.fixture
def edit(client, submit):
    """Open a page and edit an expense in its list."""

    def send(expense_id, address="/", **typed):
        return submit(client.get(address).text, f"edit-expense-{expense_id}", **typed)

    return send


@pytest.fixture
def delete(client, submit):
    """Open a page and delete an expense in its list."""

    def send(expense_id, address="/"):
        return submit(client.get(address).text, f"delete-expense-{expense_id}")

    return send


@pytest.fixture
def saved(make_tracker):
    """The expenses that a fresh run finds in a month."""

    def read(month="2024-03"):
        return [
            (e.id, e.amount, e.category, e.description, e.date)
            for e in make_tracker().view_month(month).expenses.rows
        ]

    return read


# ── editing ───────────────────────────────────────────────────────────────────


def test_editing_an_expense_saves_it_and_shows_the_new_list_and_totals(lunch, edit, saved):
    response = edit(lunch, amount="20", category="Bills", description="Feast", date="2024-03-05")
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Expense updated" in text and "It went to" not in text
    assert "Total Expenses $20.00" in text and "Feast" in text and "5 Mar" in text
    assert "Lunch" not in text
    assert saved() == [(lunch, 20, "Bills", "Feast", "2024-03-05")]


def test_the_form_starts_with_what_is_saved(lunch, client):
    fields = read_form(client.get("/").text, f"edit-expense-{lunch}")[2]
    lunch_details = {
        "amount": "12.50", "category": "Food", "description": "Lunch", "date": "2024-03-04"
    }
    assert lunch_details.items() <= fields.items()


def test_an_out_of_date_form_only_changes_what_was_changed_in_it(
    tracker, client, submit, make_tracker, saved
):
    tracker.piggy_bank.set_balance(100)
    tracker.add_expense(80, "Food", "Feast", "2024-03-09", from_piggy_bank=True)
    page = client.get("/").text
    make_tracker().edit_expense(1, 60, date="2024-03-10")
    submit(page, "edit-expense-1", description="Banquet")
    assert saved() == [(1, 60, "Food", "Banquet", "2024-03-10")]
    assert make_tracker().piggy_bank.balance == 40
    submit(page, "edit-expense-1", category="Bills")
    submit(page, "edit-expense-1", date="2024-03-11")
    assert saved() == [(1, 60, "Bills", "Banquet", "2024-03-11")]
    submit(page, "edit-expense-1", amount="50")
    assert saved() == [(1, 50, "Bills", "Banquet", "2024-03-11")]


def test_saving_without_changing_anything_says_so(lunch, edit, saved):
    before = saved()
    response = edit(lunch)
    assert response.status_code == 422
    assert_shown_beside_the_form(response, "Nothing to change")
    assert saved() == before


def test_a_description_can_be_cleared(lunch, edit, saved):
    assert edit(lunch, description="").status_code == 200
    assert saved() == [(lunch, 12.5, "Food", "", "2024-03-04")]


def test_an_expense_whose_category_left_the_config_can_keep_it(lunch, rename_category, edit, saved):
    rename_category("Food", "Groceries")
    assert edit(lunch, amount="13").status_code == 200
    assert saved() == [(lunch, 13, "Food", "Lunch", "2024-03-04")]


def test_an_expense_moved_to_another_month_says_where_it_went(tracker, lunch, edit, saved):
    tracker.add_expense(5, "Food", "Tea", "2024-03-06")
    text = visible_text(edit(lunch, date="2024-02-10").text)
    assert "✓ Expense updated. It went to February 2024" in text
    assert "Total Expenses $5.00" in text and "Lunch" not in text
    assert saved("2024-02") == [(lunch, 12.5, "Food", "Lunch", "2024-02-10")]


@pytest.mark.parametrize("change", ["edit", "delete"])
def test_the_list_keeps_its_filter_and_sorting(tracker, edit, delete, change):
    for amount, category, description in [
        (900, "Bills", "Rent"), (20, "Food", "Feast"), (5, "Food", "Tea"), (1, "Food", "Gum")
    ]:
        tracker.add_expense(amount, category, description)
    address = "/?category=Food&sort=amount&reverse=true"
    response = edit(4, address, amount="6") if change == "edit" else delete(4, address)
    text = visible_text(response.text)
    assert "Showing Food by amount, reversed" in text and "Rent" not in text
    assert text.index("Feast") < text.index("Tea")
    assert f"Total Expenses ${31 if change == 'edit' else 25}.00" in text
    # The forms that come back keep them for the next change
    assert "category=Food&sort=amount&reverse=true" in read_form(response.text, "edit-expense-3")[1]


# ── deleting ──────────────────────────────────────────────────────────────────


def test_deleting_an_expense_shows_the_new_list_and_totals(tracker, lunch, delete, saved):
    tracker.add_expense(5, "Food", "Tea", "2024-03-06")
    response = delete(lunch)
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Expense deleted" in text and "Total Expenses $5.00" in text
    assert "Lunch" not in text
    assert [description for _, _, _, description, _ in saved()] == ["Tea"]


def test_deleting_asks_first(tracker, client):
    tracker.add_expense(5, "Food", 'Mom\'s "tea" <b>')
    assert "hx-confirm=\"Delete Mom&#39;s &#34;tea&#34; &lt;b&gt; for $5.00?\"" in client.get("/").text


def test_deleting_the_last_expense_that_the_filter_matches(lunch, rename_category, delete, saved):
    rename_category("Food", "Groceries")
    response = delete(lunch, "/?category=Food")
    assert response.status_code == 200 and "✓ Expense deleted" in response.text
    assert saved() == []


def test_coming_subscriptions_cannot_be_changed_here(tracker, client):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    page = client.get("/").text
    assert "Gym" in page
    assert "edit-expense" not in page and "delete-expense" not in page


# ── refused and failed changes ────────────────────────────────────────────────


# What to type in each form before sending it
CHANGES = {"edit": {"amount": "99"}, "delete": {}}


def assert_shown_beside_the_form(response, message):
    """Only the message is sent, so that the form keeps what was typed."""
    assert message in visible_text(response.text)
    assert "<form" not in response.text
    assert response.headers["hx-retarget"] == "find .messages"
    assert response.headers["hx-reswap"] == "innerHTML"


@pytest.mark.parametrize(
    "typed, message",
    [
        ({"amount": "abc"}, "Invalid amount 'abc'. Use a number, such as 12.50"),
        ({"amount": ""}, "Invalid amount ''"),
        ({"date": ""}, "Invalid date ''"),
        ({"category": ""}, "Choose a category"),
        # One of the rules that the tracker checks
        ({"category": "Fod"}, "Did you mean Food?"),
    ],
)
def test_a_refused_edit_says_why_and_changes_nothing(lunch, edit, saved, typed, message):
    before = saved()
    response = edit(lunch, **({"description": "Feast"} | typed))
    assert response.status_code == 422
    assert_shown_beside_the_form(response, message)
    assert saved() == before


@pytest.mark.parametrize("change", CHANGES)
def test_an_expense_deleted_elsewhere(tracker, lunch, client, submit, make_tracker, saved, change):
    tracker.add_expense(5, "Food", "Tea", "2024-03-06")
    page = client.get("/").text
    make_tracker().delete_expense(lunch)
    before = saved()
    response = submit(page, f"{change}-expense-{lunch}", **CHANGES[change])
    assert response.status_code == 404
    assert_shown_beside_the_form(response, f"No expense with ID {lunch}")
    assert saved() == before


@pytest.mark.parametrize("change", CHANGES)
def test_a_failed_or_busy_save_changes_nothing(
    lunch, client, submit, saved, busy_database, break_saves, change
):
    page = client.get("/").text
    before = saved()
    with busy_database():
        response = submit(page, f"{change}-expense-{lunch}", **CHANGES[change])
    assert response.status_code == 503
    assert_shown_beside_the_form(response, "is busy")
    break_saves("expenses")
    response = submit(page, f"{change}-expense-{lunch}", **CHANGES[change])
    assert response.status_code == 500
    assert_shown_beside_the_form(response, "disk full")
    assert saved() == before


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("origin", [None, "null", "http://evil.example"])
def test_a_change_from_another_site_is_refused(lunch, client, submit, saved, change, origin):
    page = client.get("/").text
    before = saved()
    del client.headers["Origin"]
    if origin is not None:
        client.headers["Origin"] = origin
    assert submit(page, f"{change}-expense-{lunch}", **CHANGES[change]).status_code == 403
    assert saved() == before


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
@pytest.mark.parametrize(
    "address, status",
    [
        ("/expenses/1", 400),
        ("/expenses/1?month=2024-13", 400),
        ("/expenses/lunch?month=2024-03", 400),
        ("/expenses/99?month=2024-03", 404),
        (f"/expenses/{10**30}?month=2024-03", 404),
    ],
)
def test_an_unusable_address_changes_nothing(lunch, client, saved, method, address, status):
    before = saved()
    typed = {"amount": "1", "category": "Food", "description": "x", "date": "2024-03-04"}
    assert client.request(method, address, data=typed).status_code == status
    assert saved() == before
