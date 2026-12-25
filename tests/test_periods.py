import re
from datetime import datetime

import pytest

from errors import ExCalError
from printing import print_expense_list, print_summary

pytestmark = pytest.mark.usefixtures("fixed_now")


def rows(output):
    """The (ID, description) pairs of a printed expense table."""
    return re.findall(r"^(\d+) .* (\S+)$", output, re.MULTILINE)


def test_year_view_covers_every_month_with_per_month_ids(tracker, capsys):
    tracker.add_expense(10, "Food", "jan", "2023-01-02")
    tracker.add_expense(20, "Food", "dec1", "2023-12-02")
    tracker.add_expense(30, "Food", "dec2", "2023-12-03")
    tracker.add_expense(99, "Food", "other", "2024-01-03")
    capsys.readouterr()

    print_expense_list(tracker.view_all_expenses("2023"))
    out = capsys.readouterr().out
    assert rows(out) == [("0", "jan"), ("0", "dec1"), ("1", "dec2")]
    assert "Total Expenses: $60.00" in out


def test_view_without_options_shows_the_current_month(tracker, capsys):
    tracker.add_expense(10, "Food", "jan", "2024-01-02")
    tracker.add_expense(20, "Food", "mar", "2024-03-02")
    capsys.readouterr()

    print_expense_list(tracker.view_all_expenses())
    assert rows(capsys.readouterr().out) == [("0", "mar")]
    print_expense_list(tracker.view_all_expenses(month="1"))
    assert rows(capsys.readouterr().out) == [("0", "jan")]


def test_year_summary_adds_up_salaries_and_expenses(tracker, capsys):
    tracker.set_salary(1000, "2023", "1")
    tracker.set_salary(2000, "2023", "2")
    tracker.add_expense(500, "Food", "x", "2023-02-02")
    capsys.readouterr()

    print_summary(tracker.view_summary("2023"))
    out = capsys.readouterr().out
    assert "Summary for 2023:" in out
    assert "Total Expenses: $500.00" in out
    assert "Salary: $3,000.00" in out
    assert "Remaining Budget: $2,500.00" in out


def test_year_skips_months_without_a_file(tracker, capsys):
    tracker.subscriptions_manager.add_subscription(10, "Bills", "Gym", "2023-07-05")
    tracker.add_expense(5, "Food", "lunch", "2024-02-01")
    capsys.readouterr()
    print_summary(tracker.view_summary("2024"))
    assert "Total Expenses: $15.00" in capsys.readouterr().out  # Only February's Gym and lunch

    tracker.add_expense(5, "Food", "planned", "2024-06-01")
    capsys.readouterr()
    print_summary(tracker.view_summary("2024"))
    assert "Total Expenses: $30.00" in capsys.readouterr().out  # June's Gym and expense too


def test_delete_with_a_year_needs_a_month(tracker, make_tracker):
    tracker.add_expense(10, "Food", "kept", "2023-03-02")
    with pytest.raises(ExCalError, match="-m"):
        tracker.delete_expense(0, "2023")
    assert len(make_tracker().get_expenses(datetime(2023, 3, 1))) == 1


@pytest.mark.parametrize("year, month", [("2023", "13"), ("2023", "0"), ("2023", "x"), ("x", "1"), ("23", "1")])
def test_invalid_year_or_month(tracker, year, month):
    for call in (
        tracker.view_all_expenses,
        tracker.view_summary,
        tracker.view_salary,
        lambda y, m: tracker.set_salary(5, y, m),
        lambda y, m: tracker.delete_expense(0, y, m),
    ):
        with pytest.raises(ExCalError, match="Invalid (year|month)"):
            call(year, month)


def test_add_rejects_unknown_category_and_bad_date(tracker, month_is_saved):
    with pytest.raises(ExCalError, match="Category Nope"):
        tracker.add_expense(5, "Nope", "x")
    with pytest.raises(ExCalError, match="Invalid date"):
        tracker.add_expense(5, "Food", "x", "2023-13-01")
    assert not month_is_saved()
    assert not any(month_is_saved("2023", str(month)) for month in range(1, 13))
