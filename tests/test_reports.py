"""The data that reports return, for front ends other than the command line."""

import pytest

from errors import ExCalError

pytestmark = pytest.mark.usefixtures("fixed_now")

MISSING_FEBRUARY = "No saved data for 2024-02. Skipped because nothing is tracked there."


def test_reports_return_data_and_print_nothing(tracker, capsys):
    tracker.set_salary(1000, "2024", "3")
    tracker.deposit(200, "2024", "3")
    tracker.add_expense(500, "Food", "lunch", "2024-03-02")
    tracker.add_expense(50, "Bills", "trip", "2024-03-03", from_piggy_bank=True)

    expenses = tracker.view_all_expenses()
    assert [(i, e.description) for i, e in expenses.rows] == [(0, "lunch"), (1, "trip")]
    assert (expenses.total, expenses.budgeted_total, expenses.deposited) == (550, 500, 200)

    summary = tracker.view_summary()
    assert (summary.total, summary.salary, summary.remaining) == (500, 1000, 300)
    needs, _, savings = summary.brackets
    assert (needs.name, needs.amount, needs.share) == ("Needs", 500, 0.625)
    assert (needs.goal.percent, needs.goal.difference, needs.goal.verdict) == (50, 100, "over")
    assert [(line.name, line.amount) for line in savings.lines] == [("Remaining budget", 300)]
    assert (summary.piggy_bank.spent, summary.piggy_bank.balance) == (50, 150)
    assert capsys.readouterr().out == ""


def test_warnings_come_with_the_result(tracker):
    tracker.add_expense(10, "Food", "jan", "2024-01-02")
    tracker.set_salary(1000, "2024", "3")
    assert tracker.view_all_expenses("2024").warnings == [MISSING_FEBRUARY]
    assert tracker.view_summary("2024").warnings == [
        MISSING_FEBRUARY,
        "No salary set for 2024-01. Goals and remaining budget will look worse than they are.",
    ]


@pytest.mark.json_files
def test_warnings_come_with_an_error_that_follows_them(tracker, data_dir):
    tracker.set_salary(1000, "2024", "3")
    (data_dir / "2024-01").write_text("[]")
    for report in (tracker.view_all_expenses, tracker.view_summary):
        with pytest.raises(ExCalError, match="corrupt") as error:
            report("2024")
        assert error.value.warnings == [MISSING_FEBRUARY]


def test_an_unsaved_month_has_an_empty_summary(tracker):
    summary = tracker.view_summary("2024", "2")
    assert summary.is_empty
    assert summary.warnings == [MISSING_FEBRUARY]
