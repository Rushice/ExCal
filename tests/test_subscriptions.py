from datetime import datetime

import pytest

from errors import ExCalError
from printing import print_subscription_change

JAN = datetime(2024, 1, 1)


@pytest.fixture
def subscriptions(tracker):
    manager = tracker.subscriptions_manager
    manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    return manager


def saved(make_tracker):
    """The descriptions of the subscriptions a fresh run finds."""
    return [s.description for s in make_tracker().subscriptions_manager.subscriptions]


def test_month_changes_do_not_leak_into_subscriptions(tracker, subscriptions, make_tracker):
    tracker.add_expense(7, "Food", "lunch", "2024-01-05")
    tracker.get_expenses(JAN)[0].amount = 1
    tracker.delete_expense(0, "2024", "1")

    assert [(s.description, s.amount) for s in subscriptions.subscriptions] == [("Gym", 98)]
    subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    assert saved(make_tracker) == ["Gym", "Music"]


def test_update_and_delete(subscriptions, make_tracker):
    subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    subscriptions.update_subscription(0, 50, "Bills", "Pool", "2023-07-05")
    assert saved(make_tracker) == ["Pool", "Music"]
    subscriptions.delete_subscription(0)
    assert saved(make_tracker) == ["Music"]


@pytest.mark.parametrize("index", [-1, 1])
def test_unknown_ids_are_rejected(subscriptions, make_tracker, index):
    with pytest.raises(ExCalError, match="does not exist"):
        subscriptions.update_subscription(index, 5, "Bills", "x", "2023-07-05")
    with pytest.raises(ExCalError, match="does not exist"):
        subscriptions.delete_subscription(index)
    assert saved(make_tracker) == ["Gym"]


@pytest.mark.parametrize("amount", [float("nan"), 0, -50])
def test_bad_amounts_are_rejected(subscriptions, make_tracker, amount):
    with pytest.raises(ExCalError, match="Amount"):
        subscriptions.add_subscription(amount, "Bills", "x", "2023-07-05")
    with pytest.raises(ExCalError, match="Amount"):
        subscriptions.update_subscription(0, amount, "Bills", "x", "2023-07-05")
    assert saved(make_tracker) == ["Gym"]


@pytest.mark.json_files
@pytest.mark.parametrize("content", ["", '[{"amount": 98', "5", '[{"amount": 1}]'])
def test_corrupt_file_is_never_overwritten(make_tracker, data_dir, content):
    path = data_dir / "subscriptions.json"
    path.write_text(content)
    with pytest.raises(ExCalError, match="corrupt"):
        make_tracker()
    assert path.read_text() == content


def test_failed_save_keeps_old_subscriptions(subscriptions, make_tracker, break_saves):
    break_saves()
    with pytest.raises(ExCalError, match="disk full"):
        subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    with pytest.raises(ExCalError, match="disk full"):
        subscriptions.delete_subscription(0)

    assert saved(make_tracker) == ["Gym"]
    assert [s.description for s in subscriptions.subscriptions] == ["Gym"]


@pytest.mark.parametrize(
    "start, month, expected",
    [
        ("2023-07-05", datetime(2024, 1, 1), ["2024-01-05"]),  # Earlier year, later month
        ("2023-12-31", datetime(2024, 2, 1), ["2024-02-29"]),  # Billing day clamped
        ("2024-01-20", datetime(2024, 1, 1), ["2024-01-20"]),  # Starts during the month
        ("2024-02-01", datetime(2024, 1, 1), []),  # Starts after the month
    ],
)
def test_new_month_includes_only_started_subscriptions(tracker, start, month, expected):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", start)
    assert [e.date for e in tracker.get_expenses(month)] == expected


def test_existing_month_is_not_changed_by_new_subscriptions(make_tracker):
    tracker = make_tracker()
    tracker.add_expense(7, "Food", "lunch", "2024-01-05")
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    assert [e.description for e in make_tracker().get_expenses(JAN)] == ["lunch"]


def test_start_date_is_normalised_and_validated(tracker, make_tracker):
    manager = tracker.subscriptions_manager
    manager.add_subscription(98, "Bills", "Gym", "2023/7/5")
    assert manager.subscriptions[0].date == "2023-07-05"
    with pytest.raises(ExCalError, match="Invalid date"):
        manager.add_subscription(98, "Bills", "Bad", "2023-13-01")
    with pytest.raises(ExCalError, match="Invalid date"):
        manager.update_subscription(0, 98, "Bills", "Bad", "soon")
    assert saved(make_tracker) == ["Gym"]


@pytest.mark.json_files
def test_undated_subscription_gives_a_clear_error(make_tracker, data_dir):
    (data_dir / "subscriptions.json").write_text(
        '[{"amount": 98, "category": "Bills", "description": "Gym", "date": "-"}]'
    )
    tracker = make_tracker()
    with pytest.raises(ExCalError, match="invalid start date"):
        tracker.get_expenses(JAN)
    tracker.subscriptions_manager.update_subscription(0, 98, "Bills", "Gym", "2023-07-05")
    assert [e.date for e in tracker.get_expenses(JAN)] == ["2024-01-05"]


def test_messages_describe_the_subscription(tracker, capsys):
    manager = tracker.subscriptions_manager
    print_subscription_change("Added", manager.add_subscription(98, "Bills", "Gym", "2023-07-05"))
    print_subscription_change("Updated", manager.update_subscription(0, 1200.5, "Food", "Meals", "2024-01-02"))
    print_subscription_change("Deleted", manager.delete_subscription(0))
    assert capsys.readouterr().out.splitlines() == [
        "✓ Added subscription Gym: $98.00 in Bills, starting 2023-07-05",
        "✓ Updated subscription Meals: $1,200.50 in Food, starting 2024-01-02",
        "✓ Deleted subscription Meals: $1,200.50 in Food, starting 2024-01-02",
    ]
