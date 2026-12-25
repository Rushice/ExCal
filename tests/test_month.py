"""The command behind the web app's month page."""

import pytest

from errors import ExCalError

pytestmark = pytest.mark.usefixtures("fixed_now")


def descriptions(expenses):
    return [e.description for e in expenses]


def test_a_saved_month_has_everything_its_page_shows(tracker):
    tracker.piggy_bank.set_balance(100)
    tracker.add_expense(30, "Bills", "power", "2024-03-02")
    tracker.add_expense(80, "Food", "feast", "2024-03-01", from_piggy_bank=True)
    tracker.set_salary(4000)
    tracker.deposit(25)
    tracker.add_expense(1, "Food", "another month", "2024-02-01")

    view = tracker.view_month()
    assert (view.month, view.previous, view.next) == ("2024-03", "2024-02", "2024-04")
    assert descriptions(view.expenses.rows) == ["power", "feast"]
    assert (view.expenses.total, view.expenses.budgeted_total) == (110, 30)
    assert (view.salary, view.expenses.deposited) == (4000, 25)
    assert view.is_saved and view.expenses.warnings == view.coming_subscriptions == []


def test_filtering_and_sorting_a_month(tracker):
    for amount, category, description in [(5, "Food", "a"), (9, "Bills", "b"), (7, "Food", "c")]:
        tracker.add_expense(amount, category, description, "2024-01-05")
    tracker.deposit(25, "2024", "1")

    view = tracker.view_month("2024-01", categories=["foo"], sort="amount", reverse=True)
    assert descriptions(view.expenses.rows) == ["c", "a"]
    assert (view.expenses.total, view.expenses.deposited) == (12, 0)
    assert (view.category_choices, view.chosen_categories) == (["Food", "Bills"], ["Food"])


def test_a_category_that_left_the_config_can_be_chosen_in_months_that_use_it(tracker):
    tracker.add_expense(5, "Food", "old", "2024-01-05")
    tracker.category_manager.categories = tracker.category_manager.categories[1:]
    view = tracker.view_month("2024-01", categories=["Food"])
    assert descriptions(view.expenses.rows) == ["old"]
    assert (view.category_choices, view.chosen_categories) == (["Bills", "Food"], ["Food"])
    assert tracker.view_month("2024-02").category_choices == ["Bills"]


def test_an_unsaved_month_lists_the_subscriptions_it_will_get_and_stays_unsaved(
    tracker, month_is_saved
):
    tracker.subscriptions_manager.add_subscription(10, "Bills", "Phone", "2024-01-31")
    tracker.subscriptions_manager.add_subscription(20, "Food", "Later", "2024-03-01")
    view = tracker.view_month("2024-02")
    assert not view.is_saved
    assert view.expenses.rows == []
    assert view.expenses.warnings == [
        "No saved data for 2024-02. Skipped because nothing is tracked there."
    ]
    [coming] = view.coming_subscriptions
    assert (coming.description, coming.date) == ("Phone", "2024-02-29")
    assert not month_is_saved("2024", "2")


@pytest.mark.parametrize(
    "month, previous, following",
    [
        ("2023-12", "2023-11", "2024-01"),
        ("2024-01", "2023-12", "2024-02"),
        ("1000-01", None, "1000-02"),
        ("9999-12", "9999-11", None),
    ],
)
def test_months_beside_a_month(tracker, month, previous, following):
    view = tracker.view_month(month)
    assert (view.previous, view.next) == (previous, following)


@pytest.mark.parametrize("month", ["", "2024", "2024-13", "2024-00", "2024-3", "0999-01", "x", "２０２４-01"])
def test_an_invalid_month_is_refused(tracker, month):
    with pytest.raises(ExCalError, match=f"Invalid month '{month}'. Use YYYY-MM"):
        tracker.view_month(month)


def test_an_unknown_sort_is_refused(tracker):
    with pytest.raises(ExCalError, match="Can't sort by 'size'. Use date, amount, category or description"):
        tracker.view_month(sort="size")


def test_everything_comes_from_one_moment(make_tracker, monkeypatch):
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    tracker, other = make_tracker(), make_tracker()
    read_salary = tracker.store.get_salary

    def save_elsewhere_first(month):
        # The expenses have been read by now, but not the salary
        monkeypatch.setattr(tracker.store, "get_salary", read_salary)
        other.add_expense(5, "Food", "late", "2024-01-03")
        other.set_salary(500, "2024", "1")
        return read_salary(month)

    monkeypatch.setattr(tracker.store, "get_salary", save_elsewhere_first)
    during, after = tracker.view_month("2024-01"), tracker.view_month("2024-01")
    assert (during.expenses.total, during.salary) == (40, 0)
    assert (after.expenses.total, after.salary) == (45, 500)
