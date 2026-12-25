from datetime import datetime

import pytest

from category_manager import match_name
from errors import ExCalError
from printing import print_added_expense, print_expense_list

NAMES = ["Food", "Transport", "Bills", "Treats", "Travel", "Others", "Eating out"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Food", "Food"),
        ("fOOD", "Food"),
        (" food ", "Food"),
        ("trans", "Transport"),
        ("b", "Bills"),
        ("eating", "Eating out"),
    ],
)
def test_clear_matches(text, expected):
    assert match_name(text, NAMES) == expected


def test_a_full_name_wins_over_longer_names():
    assert match_name("car", ["Car insurance", "Car"]) == "Car"


@pytest.mark.parametrize(
    "text, message",
    [
        ("tra", "Category tra could be Transport or Travel$"),
        ("t", "could be Transport, Treats or Travel$"),
        ("Trvel", r"Category Trvel does not exist. Did you mean Travel\?"),
        ("Fod", r"Did you mean Food\?"),
        # Not typos, so nothing is suggested
        ("Sports", "does not exist. Use 'categories'"),
        ("Rent", "does not exist. Use 'categories'"),
        ("", "does not exist. Use 'categories'"),
        ("  ", "does not exist. Use 'categories'"),
    ],
)
def test_unclear_names_are_never_guessed(text, message):
    with pytest.raises(ExCalError, match=message):
        match_name(text, NAMES)


def test_add_saves_the_full_name_and_reports_it(make_tracker, capsys):
    print_added_expense(make_tracker().add_expense(5, "foo", "lunch", "2024-01-02"))
    assert "✓ Added $5.00 to Food" in capsys.readouterr().out
    assert make_tracker().get_expenses(datetime(2024, 1, 1))[0].category == "Food"


def test_typos_are_not_saved(tracker, make_tracker, month_is_saved):
    with pytest.raises(ExCalError, match="Did you mean Food"):
        tracker.add_expense(5, "Fod", "lunch", "2024-01-02")
    with pytest.raises(ExCalError, match="Did you mean Bills"):
        tracker.subscriptions_manager.add_subscription(5, "Bils", "Gym", "2024-01-02")
    assert not month_is_saved("2024", "1")
    assert make_tracker().subscriptions_manager.subscriptions == []


def test_subscriptions_save_the_full_name(tracker, make_tracker):
    manager = tracker.subscriptions_manager
    manager.add_subscription(5, "bill", "Gym", "2024-01-02")
    manager.update_subscription(1, 5, "foo", "Meals", "2024-01-02")
    [(_, saved)] = make_tracker().subscriptions_manager.subscriptions
    assert saved.category == "Food"


def test_view_filter_matches_the_same_way(tracker, capsys):
    tracker.add_expense(5, "Food", "lunch", "2024-01-02")
    tracker.add_expense(6, "Bills", "rent", "2024-01-02")
    capsys.readouterr()
    print_expense_list(tracker.view_all_expenses("2024", "1", categories=["foo"]))
    assert "Total Expenses: $5.00" in capsys.readouterr().out
    with pytest.raises(ExCalError, match="Did you mean Food"):
        print_expense_list(tracker.view_all_expenses("2024", "1", categories=["Fod"]))
