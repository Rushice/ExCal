from datetime import datetime

import pytest

from errors import AlreadySavedError, ExCalError, NotFoundError
from printing import print_added_expense, print_salary_change

JAN = datetime(2024, 1, 1)
FEB = datetime(2024, 2, 1)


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


def test_a_form_token_only_saves_once(make_tracker):
    make_tracker().add_expense(5, "Food", "a", "2024-01-05", form_token="token 1")
    with pytest.raises(AlreadySavedError, match="already saved"):
        make_tracker().add_expense(6, "Food", "b", "2024-01-05", form_token="token 1")
    make_tracker().add_expense(5, "Food", "c", "2024-01-05", form_token="token 2")
    assert descriptions(make_tracker()) == ["a", "c"]


@pytest.mark.parametrize("expense_id", [-1, 0, 4, 10**30])
def test_delete_rejects_unknown_ids(make_tracker, expense_id):
    tracker = make_tracker()
    add_three(tracker)
    with pytest.raises(NotFoundError, match=f"^No expense with ID {expense_id}$"):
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
    return [(e.id, e.description) for e in make_tracker().view_all_expenses(*period).rows]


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


def test_amounts_are_exact_to_the_cent(make_tracker):
    for amount in (0.29, 1.1, 1234567890.12):
        make_tracker().add_expense(amount, "Food", "x", "2024-01-02")
        make_tracker().deposit(0.1, "2024", "1")
    assert [e.amount for e in make_tracker().get_expenses(JAN)] == [0.29, 1.1, 1234567890.12]
    assert make_tracker().piggy_bank.balance == make_tracker().get_deposits(JAN) == 0.3


def saved_expense(make_tracker, expense_id=1):
    """The month a fresh run lists the expense in, and its details there."""
    [found] = [
        (month.strftime("%Y-%m"), e.amount, e.category, e.description, e.date)
        for month in (JAN, FEB)
        for e in make_tracker().get_expenses(month)
        if e.id == expense_id
    ]
    return found


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"amount": 12.345}, ("2024-01", 12.35, "Food", "b", "2024-01-02")),
        ({"category": "bil"}, ("2024-01", 5, "Bills", "b", "2024-01-02")),
        ({"description": ""}, ("2024-01", 5, "Food", "", "2024-01-02")),
        ({"date": "2024/1/9"}, ("2024-01", 5, "Food", "b", "2024-01-09")),
        (
            {"amount": 6, "category": "Bills", "description": "all", "date": "2024-01-10"},
            ("2024-01", 6, "Bills", "all", "2024-01-10"),
        ),
    ],
)
def test_edit_changes_only_what_is_given(make_tracker, changes, expected):
    add_three(make_tracker())
    edited = make_tracker().edit_expense(2, **changes)
    assert (edited.id, edited.amount, edited.category, edited.description, edited.date) == (
        2, *expected[1:]
    )
    assert saved_expense(make_tracker, 2) == expected
    assert [(e.id, e.description) for e in make_tracker().get_expenses(JAN) if e.id != 2] == [
        (1, "a"), (3, "c")
    ]


@pytest.mark.parametrize("expense_id", [-1, 0, 4, 10**30])
def test_edit_rejects_unknown_ids(make_tracker, month_is_saved, expense_id):
    add_three(make_tracker())
    with pytest.raises(NotFoundError, match=f"^No expense with ID {expense_id}$"):
        make_tracker().edit_expense(expense_id, description="x", date="2024-02-01")
    assert descriptions(make_tracker()) == ["a", "b", "c"]
    assert not month_is_saved("2024", "2")


@pytest.mark.parametrize(
    "changes, message",
    [
        ({}, "Nothing to change"),
        *[({"amount": a}, "Amount") for a in (float("nan"), float("inf"), 0, -5, 0.001, 1e300)],
        ({"category": "Nope"}, "Category Nope does not exist"),
        ({"category": ""}, "does not exist"),
        ({"date": "2024-02-30"}, "Invalid date"),
        ({"date": ""}, "Invalid date"),
    ],
)
def test_a_refused_edit_changes_nothing(make_tracker, month_is_saved, changes, message):
    make_tracker().add_expense(5, "Food", "kept", "2024-01-02")
    if changes:
        changes = {"description": "lost", "date": "2024-02-01", **changes}
    with pytest.raises(ExCalError, match=message):
        make_tracker().edit_expense(1, **changes)
    assert saved_expense(make_tracker) == ("2024-01", 5, "Food", "kept", "2024-01-02")
    assert not month_is_saved("2024", "2")


def test_edit_can_keep_a_category_that_left_the_config(make_tracker, tmp_path):
    make_tracker().add_expense(5, "Bills", "rent", "2024-01-02")
    config = tmp_path / "config.toml"
    config.write_text(config.read_text().replace("'Bills'", "'Rent'"))

    make_tracker().edit_expense(1, amount=6)
    # A form sends every field, changed or not
    make_tracker().edit_expense(1, 7, "Bills", "rent", "2024-01-03")
    assert saved_expense(make_tracker) == ("2024-01", 7, "Bills", "rent", "2024-01-03")

    make_tracker().edit_expense(1, category="Rent")
    with pytest.raises(ExCalError, match="Category Bills does not exist"):
        make_tracker().edit_expense(1, category="Bills")


def test_editing_the_date_moves_the_expense_to_a_new_month_with_its_subscriptions(make_tracker):
    add_three(make_tracker())
    make_tracker().subscriptions_manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    make_tracker().edit_expense(2, date="2024-02-09")
    assert view_rows(make_tracker, "2024", "1") == [(1, "a"), (3, "c")]
    assert view_rows(make_tracker, "2024", "2") == [(2, "b"), (4, "Gym")]
    assert saved_expense(make_tracker, 2) == ("2024-02", 5, "Food", "b", "2024-02-09")


def test_editing_the_date_into_a_saved_month_does_not_add_subscriptions_again(make_tracker):
    make_tracker().add_expense(5, "Food", "moved", "2024-01-02")
    make_tracker().set_salary(4000, "2024", "2")
    make_tracker().subscriptions_manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    make_tracker().edit_expense(1, date="2024-02-09")
    assert view_rows(make_tracker, "2024", "2") == [(1, "moved")]
    assert make_tracker().get_salary(FEB) == 4000


def test_moving_the_last_expense_leaves_its_old_month_saved(make_tracker, month_is_saved):
    make_tracker().add_expense(5, "Food", "only", "2024-01-02")
    make_tracker().edit_expense(1, date="2024-02-09")
    assert month_is_saved("2024", "1")


def test_a_failed_edit_does_not_save_the_new_month(make_tracker, month_is_saved, break_saves):
    make_tracker().add_expense(5, "Food", "kept", "2024-01-02")
    break_saves("expenses")
    with pytest.raises(ExCalError, match="disk full"):
        make_tracker().edit_expense(1, date="2024-02-09")
    assert saved_expense(make_tracker) == ("2024-01", 5, "Food", "kept", "2024-01-02")
    assert not month_is_saved("2024", "2")
