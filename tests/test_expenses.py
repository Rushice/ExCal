from datetime import datetime

import pytest

from errors import ExCalError
from printing import print_added_expense, print_salary_change

JAN = datetime(2024, 1, 1)


def descriptions(tracker):
    return [e.description for e in tracker.get_expenses(JAN)]


def add_three(tracker):
    for name in ("a", "b", "c"):
        tracker.add_expense(5, "Food", name, "2024-01-02")


def test_expenses_and_salary_survive_a_restart(make_tracker):
    first = make_tracker()
    first.set_salary(4000, "2024", "1")
    first.add_expense(12.345, "Food", "lunch", "2024-01-02")

    second = make_tracker()
    [expense] = second.get_expenses(JAN)
    assert (expense.amount, expense.category, expense.date) == (12.35, "Food", "2024-01-02")
    assert second.get_salary(JAN) == 4000


def test_failed_save_keeps_old_data(tracker, make_tracker, break_saves):
    tracker.add_expense(5, "Food", "kept", "2024-01-02")
    break_saves()

    with pytest.raises(ExCalError, match="disk full"):
        tracker.add_expense(6, "Food", "lost", "2024-01-03")
    with pytest.raises(ExCalError, match="disk full"):
        tracker.delete_expense(1)
    with pytest.raises(ExCalError, match="disk full"):
        tracker.set_salary(100, "2024", "1")

    for run in (tracker, make_tracker()):
        assert descriptions(run) == ["kept"]
        assert run.get_salary(JAN) == 0


def test_delete_removes_only_the_chosen_expense(make_tracker):
    tracker = make_tracker()
    add_three(tracker)
    tracker.delete_expense(2)
    assert descriptions(make_tracker()) == ["a", "c"]


@pytest.mark.parametrize("expense_id", [-1, 0, 4, 10**30])
def test_delete_rejects_unknown_ids(make_tracker, expense_id):
    tracker = make_tracker()
    add_three(tracker)
    with pytest.raises(ExCalError, match=f"^No expense with ID {expense_id}$"):
        tracker.delete_expense(expense_id)
    assert descriptions(make_tracker()) == ["a", "b", "c"]


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), 0, -5, 0.001])
def test_add_rejects_bad_amounts(tracker, month_is_saved, amount):
    with pytest.raises(ExCalError, match="Amount"):
        tracker.add_expense(amount, "Food", "bad", "2024-01-02")
    assert not month_is_saved("2024", "1")


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), -1, -0.001])
def test_salary_rejects_bad_amounts(tracker, month_is_saved, amount):
    with pytest.raises(ExCalError, match="Amount"):
        tracker.set_salary(amount, "2024", "1")
    assert not month_is_saved("2024", "1")


def test_salary_can_be_zero(make_tracker, month_is_saved):
    make_tracker().set_salary(0, "2024", "1")
    assert month_is_saved("2024", "1")
    make_tracker().set_salary(4000, "2024", "1")
    make_tracker().set_salary(0, "2024", "1")
    assert make_tracker().get_salary(JAN) == 0


def test_add_shows_the_date_it_used(tracker, capsys):
    print_added_expense(tracker.add_expense(5, "Food", "x", "2024/1/2"))
    assert "✓ Added $5.00 to Food on 2024-01-02" in capsys.readouterr().out


def test_salary_message_shows_both_amounts_as_money(tracker, capsys):
    print_salary_change(tracker.set_salary(4000, "2024", "1"))
    assert "✓ Salary set from $0.00 to $4,000.00 for 2024-01" in capsys.readouterr().out


def view_rows(make_tracker, *period):
    """The (ID, description) pairs a fresh run lists."""
    return [(i, e.description) for i, e in make_tracker().view_all_expenses(*period).rows]


def test_ids_stay_the_same_and_are_never_reused(make_tracker):
    add_three(make_tracker())
    make_tracker().delete_expense(3)
    make_tracker().delete_expense(1)
    make_tracker().add_expense(5, "Food", "d", "2024-01-01")
    assert view_rows(make_tracker, "2024", "1") == [(2, "b"), (4, "d")]


def test_view_lists_months_in_order_whenever_their_expenses_were_added(make_tracker):
    for day, name in [("2024-02-01", "feb"), ("2024-01-09", "jan-1"), ("2024-01-02", "jan-2")]:
        make_tracker().add_expense(5, "Food", name, day)
    assert view_rows(make_tracker, "2024") == [(2, "jan-1"), (3, "jan-2"), (1, "feb")]


def test_a_month_stays_saved_after_its_last_expense_is_deleted(make_tracker, month_is_saved):
    make_tracker().add_expense(5, "Food", "only", "2024-01-02")
    make_tracker().set_salary(4000, "2024", "1")
    make_tracker().subscriptions_manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    make_tracker().delete_expense(1)
    assert month_is_saved("2024", "1")
    assert view_rows(make_tracker, "2024", "1") == []
    assert make_tracker().get_salary(JAN) == 4000


def test_open_trackers_see_each_others_changes(make_tracker):
    first, second = make_tracker(), make_tracker()
    first.add_expense(5, "Food", "a", "2024-01-02")
    second.add_expense(5, "Food", "b", "2024-01-02")
    first.deposit(10, "2024", "1")
    second.deposit(5, "2024", "1")
    second.set_salary(100, "2024", "1")
    for run in (first, second):
        assert descriptions(run) == ["a", "b"]
        assert (run.get_deposits(JAN), run.get_salary(JAN), run.piggy_bank.balance) == (15, 100, 15)


def test_amounts_are_exact_to_the_cent(make_tracker):
    for amount in (0.29, 1.1, 1234567890.12):
        make_tracker().add_expense(amount, "Food", "x", "2024-01-02")
        make_tracker().deposit(0.1, "2024", "1")
    assert [e.amount for e in make_tracker().get_expenses(JAN)] == [0.29, 1.1, 1234567890.12]
    assert make_tracker().piggy_bank.balance == make_tracker().get_deposits(JAN) == 0.3
