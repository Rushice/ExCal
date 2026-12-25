from datetime import datetime

import pytest

from errors import ExCalError, NotFoundError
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
    tracker.delete_expense(1)

    assert [(s.description, s.amount) for s in subscriptions.subscriptions] == [("Gym", 98)]
    subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    assert saved(make_tracker) == ["Gym", "Music"]


def test_update_and_delete(subscriptions, make_tracker):
    subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    subscriptions.update_subscription(1, 50, "Bills", "Pool", "2023-07-05")
    assert saved(make_tracker) == ["Pool", "Music"]
    subscriptions.delete_subscription(1)
    assert saved(make_tracker) == ["Music"]


@pytest.mark.parametrize("subscription_id", [-1, 0, 2, 10**30])
def test_unknown_ids_are_rejected(subscriptions, make_tracker, subscription_id):
    with pytest.raises(NotFoundError, match=f"^Subscription with ID {subscription_id} does not exist"):
        subscriptions.update_subscription(subscription_id, 5, "Bills", "x", "2023-07-05")
    with pytest.raises(NotFoundError, match=f"^Subscription with ID {subscription_id} does not exist"):
        subscriptions.delete_subscription(subscription_id)
    assert saved(make_tracker) == ["Gym"]


@pytest.mark.parametrize("amount", [float("nan"), 0, -50])
def test_bad_amounts_are_rejected(subscriptions, make_tracker, amount):
    with pytest.raises(ExCalError, match="Amount"):
        subscriptions.add_subscription(amount, "Bills", "x", "2023-07-05")
    with pytest.raises(ExCalError, match="Amount"):
        subscriptions.update_subscription(1, amount, "Bills", "x", "2023-07-05")
    assert saved(make_tracker) == ["Gym"]


def test_failed_save_keeps_old_subscriptions(subscriptions, make_tracker, break_saves):
    break_saves()
    with pytest.raises(ExCalError, match="disk full"):
        subscriptions.add_subscription(10, "Bills", "Music", "2023-07-05")
    with pytest.raises(ExCalError, match="disk full"):
        subscriptions.delete_subscription(1)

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
    tracker.set_salary(4000, str(month.year), str(month.month))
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
        manager.update_subscription(1, 98, "Bills", "Bad", "soon")
    assert saved(make_tracker) == ["Gym"]


def test_messages_describe_the_subscription(tracker, capsys):
    manager = tracker.subscriptions_manager
    print_subscription_change("Added", manager.add_subscription(98, "Bills", "Gym", "2023-07-05"))
    print_subscription_change("Updated", manager.update_subscription(1, 1200.5, "Food", "Meals", "2024-01-02"))
    print_subscription_change("Deleted", manager.delete_subscription(1))
    assert capsys.readouterr().out.splitlines() == [
        "✓ Added subscription Gym: $98.00 in Bills, starting 2023-07-05",
        "✓ Updated subscription Meals: $1,200.50 in Food, starting 2024-01-02",
        "✓ Deleted subscription Meals: $1,200.50 in Food, starting 2024-01-02",
    ]


def test_ids_stay_the_same_and_are_never_reused(make_tracker):
    def ids():
        return [(s.id, s.description) for s in make_tracker().subscriptions_manager.subscriptions]

    for name in ("a", "b", "c"):
        make_tracker().subscriptions_manager.add_subscription(5, "Bills", name, "2024-01-01")
    make_tracker().subscriptions_manager.delete_subscription(3)
    make_tracker().subscriptions_manager.delete_subscription(1)
    make_tracker().subscriptions_manager.add_subscription(5, "Bills", "d", "2024-01-01")
    make_tracker().subscriptions_manager.update_subscription(2, 5, "Bills", "B", "2024-01-01")
    assert ids() == [(2, "B"), (4, "d")]


@pytest.mark.parametrize(
    "save, expected",
    [
        (lambda t: t.add_expense(5, "Food", "lunch", "2024-01-02"), ["Gym", "lunch"]),
        (lambda t: t.set_salary(5, "2024", "1"), ["Gym"]),
        (lambda t: t.deposit(5, "2024", "1"), ["Gym"]),
        (lambda t: t.set_deposits(5, "2024", "1"), ["Gym"]),
    ],
)
def test_the_first_change_in_a_month_adds_its_subscriptions_once(
    subscriptions, make_tracker, save, expected
):
    for _ in range(2):
        save(make_tracker())
    descriptions = [e.description for e in make_tracker().get_expenses(JAN)]
    assert descriptions == expected + expected[1:]


def test_looking_or_a_refused_command_never_saves_the_month(
    subscriptions, make_tracker, month_is_saved
):
    make_tracker().view_all_expenses("2024", "1")
    make_tracker().view_salary("2024", "1")
    make_tracker().view_summary("2024", "1")
    with pytest.raises(ExCalError, match="only \\$0.00"):
        make_tracker().add_expense(5, "Food", "x", "2024-01-02", from_piggy_bank=True)
    with pytest.raises(ExCalError, match="only \\$0.00"):
        make_tracker().deposit(-5, "2024", "1")
    with pytest.raises(ExCalError, match="No expense"):
        make_tracker().delete_expense(1)
    assert not month_is_saved("2024", "1")
