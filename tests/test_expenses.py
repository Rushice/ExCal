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


@pytest.mark.json_files
@pytest.mark.parametrize(
    "content",
    [b"", b'{"salary": 4000, "expenses": [{"amo', b"[]", b'{"expenses": [{"amount": 1}]}', b"\xff"],
)
def test_corrupt_month_is_never_overwritten(tracker, data_dir, content):
    path = data_dir / "2024-01"
    path.write_bytes(content)

    with pytest.raises(ExCalError, match="corrupt"):
        tracker.add_expense(5, "Food", "snack", "2024-01-02")
    with pytest.raises(ExCalError, match="corrupt"):
        tracker.set_salary(100, "2024", "1")

    assert path.read_bytes() == content


def test_failed_save_keeps_old_data(tracker, make_tracker, break_saves):
    tracker.add_expense(5, "Food", "kept", "2024-01-02")
    break_saves()

    with pytest.raises(ExCalError, match="disk full"):
        tracker.add_expense(6, "Food", "lost", "2024-01-03")
    with pytest.raises(ExCalError, match="disk full"):
        tracker.delete_expense(0, "2024", "1")
    with pytest.raises(ExCalError, match="disk full"):
        tracker.set_salary(100, "2024", "1")

    for run in (tracker, make_tracker()):
        assert descriptions(run) == ["kept"]
        assert run.get_salary(JAN) == 0


@pytest.mark.json_files
def test_failed_save_leaves_no_temporary_file(tracker, data_dir, break_saves):
    break_saves()
    with pytest.raises(ExCalError, match="disk full"):
        tracker.add_expense(6, "Food", "lost", "2024-01-03")
    assert list(data_dir.iterdir()) == []


def test_delete_removes_only_the_chosen_expense(make_tracker):
    tracker = make_tracker()
    add_three(tracker)
    tracker.delete_expense(1, "2024", "1")
    assert descriptions(make_tracker()) == ["a", "c"]


@pytest.mark.parametrize("expense_id", [-1, 3, 99])
def test_delete_rejects_unknown_ids(make_tracker, expense_id):
    tracker = make_tracker()
    add_three(tracker)
    with pytest.raises(ExCalError, match="No expense with ID"):
        tracker.delete_expense(expense_id, "2024", "1")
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


@pytest.mark.json_files
@pytest.mark.parametrize(
    "content, reason",
    [
        ('{"salary": "4000", "expenses": []}', "salary must be a number"),
        ('{"salary": true, "expenses": []}', "salary must be a number"),
        ('{"expenses": [{"amount": "5", "category": "Food", "description": "x", "date": "2024-01-01"}]}',
         "amount must be a number"),
        ('{"expenses": [{"amount": 5, "category": null, "description": "x", "date": "2024-01-01"}]}',
         "category must be text"),
        ('{"expenses": [{"amount": 5, "category": "Food", "description": "x", "date": 5}]}',
         "date must be text"),
        ('{"expenses": [{"amount": 5, "category": "Food", "description": "x", "date": "2024-01-01", '
         '"from_piggy_bank": "yes"}]}',
         "from_piggy_bank must be true or false"),
    ],
)
def test_wrong_types_are_reported_as_corrupt(tracker, data_dir, content, reason):
    path = data_dir / "2024-01"
    path.write_text(content)
    with pytest.raises(ExCalError, match=f"corrupt.*{reason}"):
        tracker.get_expenses(JAN)
    with pytest.raises(ExCalError, match="corrupt"):
        tracker.add_expense(5, "Food", "x", "2024-01-02")
    assert path.read_text() == content


@pytest.mark.json_files
def test_missing_salary_counts_as_zero(tracker, data_dir):
    (data_dir / "2024-01").write_text('{"salary": null, "expenses": []}')
    tracker.set_salary(5, "2024", "1")
    assert tracker.get_salary(JAN) == 5


def test_add_shows_the_date_it_used(tracker, capsys):
    print_added_expense(tracker.add_expense(5, "Food", "x", "2024/1/2"))
    assert "✓ Added $5.00 to Food on 2024-01-02" in capsys.readouterr().out


def test_salary_message_shows_both_amounts_as_money(tracker, capsys):
    print_salary_change(tracker.set_salary(4000, "2024", "1"))
    assert "✓ Salary set from $0.00 to $4,000.00 for 2024-01" in capsys.readouterr().out
