import re

import pytest

from errors import ExCalError
from printing import print_expense_list, print_summary

pytestmark = pytest.mark.usefixtures("fixed_now")


@pytest.fixture
def view(tracker, capsys):
    """Show expenses and return their (ID, description) pairs and the total."""
    for amount, category, description, date in [
        (30, "Food", "nov", "2023-11-20"),
        (5, "Bills", "jan-b", "2024-01-20"),
        (20, "Food", "Jan-a", "2024-01-10"),
        (10, "Food", "mar", "2024-03-05"),
        (7, "Bills", "jun", "2024-06-01"),
    ]:
        tracker.add_expense(amount, category, description, date)

    def run(*args, **kwargs):
        capsys.readouterr()
        print_expense_list(tracker.view_all_expenses(*args, **kwargs))
        out = capsys.readouterr().out
        total = re.search(r"Total Expenses: \$(\S+)", out)
        rows = re.findall(r"^(\d+) .* (\S+)$", out, re.MULTILINE)
        return [(int(i), d) for i, d in rows], total and float(total[1])

    return run


@pytest.fixture
def show_reports(tracker):
    """Functions that print the expense list and the summary of a year or month."""
    return (
        lambda *period: print_expense_list(tracker.view_all_expenses(*period)),
        lambda *period: print_summary(tracker.view_summary(*period)),
    )


def names(result):
    return [description for _, description in result[0]]


def test_category_filter_keeps_ids_and_totals_only_matches(view):
    assert view("2024", "1", categories=["food"]) == ([(1, "Jan-a")], 20)
    assert names(view("2024", categories=["Food", "Bills"])) == ["jan-b", "Jan-a", "mar", "jun"]


def test_unknown_category_is_rejected(view):
    with pytest.raises(ExCalError, match="Category Nope"):
        view("2024", categories=["Nope"])


def test_category_removed_from_the_config_can_still_be_found(view, tracker):
    tracker.category_manager.categories = []
    assert names(view("2024", "3", categories=["Food"])) == ["mar"]


def test_date_range_spans_years_and_includes_both_ends(view):
    result = view(from_date="2023-11-20", to_date="2024-01-10")
    assert result == ([(0, "nov"), (1, "Jan-a")], 50)


def test_open_date_range_includes_saved_future_months(view):
    assert names(view(from_date="2024-01-15")) == ["jan-b", "mar", "jun"]


def test_date_range_skips_subscriptions_in_unsaved_months(view, tracker):
    tracker.subscriptions_manager.add_subscription(1, "Bills", "Gym", "2024-02-05")
    # February, April and May have no file, and March was saved before the subscription
    assert names(view(from_date="2024-02-01", to_date="2024-05-31")) == ["mar"]


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"to_date": "2024-01-01"}, "--from"),
        ({"from_date": "2024-02-01", "to_date": "2024-01-01"}, "must not be after"),
        ({"from_date": "2024-01-01", "year": "2024"}, "not both"),
        ({"from_date": "2024-13-01"}, "Invalid date"),
    ],
)
def test_invalid_date_ranges(view, kwargs, message):
    with pytest.raises(ExCalError, match=message):
        view(**kwargs)


@pytest.mark.parametrize(
    "sort, reverse, expected",
    [
        (None, False, ["jan-b", "Jan-a", "mar", "jun"]),
        (None, True, ["jun", "mar", "Jan-a", "jan-b"]),
        ("date", False, ["Jan-a", "jan-b", "mar", "jun"]),
        ("amount", True, ["Jan-a", "mar", "jun", "jan-b"]),
        ("category", False, ["jan-b", "jun", "Jan-a", "mar"]),
        ("description", False, ["Jan-a", "jan-b", "jun", "mar"]),
    ],
)
def test_sorting(view, sort, reverse, expected):
    assert names(view("2024", sort=sort, reverse=reverse)) == expected


def test_sorting_does_not_change_what_delete_removes(view, tracker):
    [(first_id, first), _] = view("2024", "1", sort="amount", reverse=True)[0]
    assert (first_id, first) == (1, "Jan-a")
    tracker.delete_expense(first_id, "2024", "1")
    assert names(view("2024", "1")) == ["jan-b"]


def test_no_matches_message(view, tracker, capsys):
    print_expense_list(tracker.view_all_expenses("2024", "3", categories=["Bills"]))
    assert "No matching expenses." in capsys.readouterr().out


@pytest.mark.parametrize(
    "from_date, to_date, expected",
    [
        # Saved months: 2023-11, 2024-01, 2024-03, 2024-06. Today is 2024-03-15.
        ("2024-01-01", "2024-01-31", []),
        ("2023-11-01", "2024-03-31", ["2023-12, 2024-02. Skipped"]),
        ("2023-08-15", "2023-11-30", ["2023-08 to 2023-10. Skipped"]),
        ("2024-02-01", None, ["2024-02. Skipped"]),
        ("2024-03-01", "2024-07-31", ["2024-04 to 2024-05, 2024-07. Skipped"]),
    ],
)
def test_date_range_warns_about_missing_months(view, tracker, capsys, from_date, to_date, expected):
    print_expense_list(tracker.view_all_expenses(from_date=from_date, to_date=to_date))
    warnings = [l for l in capsys.readouterr().out.splitlines() if l.startswith("Warning")]
    assert len(warnings) == len(expected)
    for warning, text in zip(warnings, expected):
        assert f"No saved data for {text}" in warning


def test_missing_months_split_at_today(tracker, capsys):
    tracker.add_expense(20, "Food", "jan", "2024-01-10")
    tracker.add_expense(7, "Bills", "jun", "2024-06-01")
    print_expense_list(tracker.view_all_expenses(from_date="2024-02-01", to_date="2024-04-30"))
    out = capsys.readouterr().out
    assert "No saved data for 2024-02 to 2024-03. Skipped" in out
    assert "No saved data for 2024-04. Skipped" in out


@pytest.mark.parametrize(
    "year, expected",
    [
        ("2023", "Warning: No saved data for 2023-01 to 2023-10, 2023-12. Skipped"),
        ("2024", "Warning: No saved data for 2024-02. Skipped"),  # Not April onwards
        ("2025", None),
    ],
)
def test_year_reports_warn_about_missing_months(view, show_reports, capsys, year, expected):
    for show in show_reports:
        show(year)
        out = capsys.readouterr().out
        assert out.count("Warning") == (1 if expected else 0)
        assert expected is None or expected in out


def test_single_month_reports_warn_when_the_month_is_not_saved(view, show_reports, capsys):
    for show in show_reports:
        show("2024", "2")
        out = capsys.readouterr().out
        assert "No saved data for 2024-02. Skipped" in out
        assert "Total Expenses" not in out
        show("2024", "3")
        assert "Warning" not in capsys.readouterr().out


@pytest.mark.json_files
def test_other_files_in_the_data_folder_are_ignored(view, data_dir):
    for name in ("2024-13", "2024-7", "2025-01.bak", "notes"):
        (data_dir / name).write_text("not a month file")
    assert names(view(from_date="2024-01-15")) == ["jan-b", "mar", "jun"]


def test_range_starting_in_a_saved_future_month(view):
    assert names(view(from_date="2024-06-01")) == ["jun"]
    assert names(view(from_date="2024-06-02")) == []
