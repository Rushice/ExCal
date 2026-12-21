import pytest

from category import PIGGY_BANK, BudgetBracket, Category

NEEDS, WANTS, SAVINGS = BudgetBracket.NEEDS, BudgetBracket.WANTS, BudgetBracket.SAVINGS


@pytest.fixture
def summary(tracker, capsys):
    """Print a summary and return its output and breakdown rows as lists of columns."""
    tracker.category_manager.categories = [
        Category("Food", NEEDS),
        Category("Bills", NEEDS),
        Category("Eating out", WANTS),
        Category("Stocks", SAVINGS),
        PIGGY_BANK,
    ]

    def run(*args):
        capsys.readouterr()
        tracker.view_summary(*args)
        out = capsys.readouterr().out
        _, _, table = out.partition("\n---")
        # The breakdown ends at the first blank line
        lines = table.splitlines()[1:]
        lines = lines[: lines.index("")] if "" in lines else lines
        rows = [(line[:24].rstrip(), *line[24:].split(maxsplit=3)) for line in lines]
        return out, rows

    return run


def test_breakdown_compares_brackets_with_goals(tracker, summary):
    tracker.set_salary(1000, "2024", "1")
    tracker.add_expense(50, "Food", "a", "2024-01-02")
    tracker.add_expense(100, "Bills", "b", "2024-01-03")
    tracker.add_expense(10, "Food", "c", "2024-01-04")
    tracker.add_expense(340, "Eating out", "d", "2024-01-05")
    tracker.add_expense(200, "Stocks", "e", "2024-01-06")

    _, rows = summary("2024", "1")
    assert rows == [
        ("Needs", "$160.00", "16.0%", "50%", "$340.00 left"),
        ("  Bills", "$100.00", "10.0%"),
        ("  Food", "$60.00", "6.0%"),
        ("Wants", "$340.00", "34.0%", "30%", "$40.00 over"),
        ("  Eating out", "$340.00", "34.0%"),
        ("Savings", "$500.00", "50.0%", "20%", "$300.00 above"),
        ("  Stocks", "$200.00", "20.0%"),
        ("  Remaining budget", "$300.00", "30.0%"),
    ]


def test_custom_goals_and_exact_match(tracker, summary):
    tracker.goals = {NEEDS: 60, WANTS: 12.5, SAVINGS: 27.5}
    tracker.set_salary(1000, "2024", "1")
    tracker.add_expense(600, "Food", "a", "2024-01-02")
    _, rows = summary("2024", "1")
    assert rows[0] == ("Needs", "$600.00", "60.0%", "60%", "on target")
    assert rows[2] == ("Wants", "$0.00", "0.0%", "12.5%", "$125.00 left")


def test_overspending_is_taken_from_savings(tracker, summary):
    tracker.set_salary(1000, "2024", "1")
    tracker.add_expense(1100, "Food", "a", "2024-01-02")
    tracker.add_expense(50, "Stocks", "b", "2024-01-03")
    out, rows = summary("2024", "1")
    assert "Remaining Budget: -$150.00" in out
    assert rows[-3:] == [
        ("Savings", "-$100.00", "-10.0%", "20%", "$300.00 short"),
        ("  Stocks", "$50.00", "5.0%"),
        ("  Remaining budget", "-$150.00", "-15.0%"),
    ]


def test_year_breakdown_combines_months(tracker, summary):
    tracker.set_salary(100, "2023", "1")
    tracker.set_salary(100, "2023", "2")
    tracker.add_expense(20, "Food", "a", "2023-01-02")
    tracker.add_expense(30, "Food", "b", "2023-02-02")
    _, rows = summary("2023")
    assert rows[0] == ("Needs", "$50.00", "25.0%", "50%", "$50.00 left")
    assert rows[-2] == ("Savings", "$150.00", "75.0%", "20%", "$110.00 above")


def test_without_a_salary_only_expense_shares_are_shown(tracker, summary):
    tracker.add_expense(30, "Food", "a", "2024-01-02")
    tracker.add_expense(10, "Eating out", "b", "2024-01-02")
    out, rows = summary("2024", "1")
    assert "% of expenses" in out
    assert "Goal" not in out
    assert rows == [
        ("Needs", "$30.00", "75.0%"),
        ("  Food", "$30.00", "75.0%"),
        ("Wants", "$10.00", "25.0%"),
        ("  Eating out", "$10.00", "25.0%"),
        ("Savings", "$0.00", "0.0%"),
    ]


def test_category_missing_from_config_is_still_counted(tracker, summary):
    tracker.set_salary(100, "2024", "1")
    tracker.add_expense(20, "Food", "a", "2024-01-02")
    tracker.category_manager.categories = []
    _, rows = summary("2024", "1")
    assert rows[-2:] == [("Not in config", "$20.00", "20.0%"), ("  Food", "$20.00", "20.0%")]


def test_salary_without_expenses_all_goes_to_savings(tracker, summary):
    tracker.set_salary(1000, "2024", "1")
    out, rows = summary("2024", "1")
    assert "Salary: $1,000.00" in out
    assert rows[-2] == ("Savings", "$1,000.00", "100.0%", "20%", "$800.00 above")


def test_nothing_recorded(summary):
    out, _ = summary("2024", "1")
    assert "No expenses recorded for 2024-01." in out


def test_expenses_totalling_zero_do_not_crash(summary, data_dir):
    # Older versions could save amounts that rounded to zero
    (data_dir / "2024-01").write_text(
        '{"salary": 0, "expenses": [{"amount": 0.0, "category": "Food", '
        '"description": "tiny", "date": "2024-01-02"}]}'
    )
    _, rows = summary("2024", "1")
    assert rows[:2] == [("Needs", "$0.00", "0.0%"), ("  Food", "$0.00", "0.0%")]


def test_year_warns_about_months_with_expenses_but_no_salary(tracker, summary):
    tracker.set_salary(4000, "2023", "12")
    for month in (1, 2, 5, 12):
        tracker.add_expense(1000, "Food", "x", f"2023-{month:02d}-02")
    out, _ = summary("2023")
    assert "Warning: No salary set for 2023-01 to 2023-02, 2023-05. Goals" in out


def test_no_salary_warning_when_goals_are_unaffected(tracker, summary):
    tracker.add_expense(10, "Food", "x", "2023-01-02")
    assert "No salary set" not in summary("2023")[0]  # No salary at all, so no goals shown
    tracker.set_salary(4000, "2023", "1")
    assert "No salary set" not in summary("2023")[0]  # Other months have no expenses
    assert "No salary set" not in summary("2023", "1")[0]


def test_deposits_come_out_of_salary_before_goals(tracker, summary):
    tracker.set_salary(4000, "2024", "1")
    tracker.add_expense(2000, "Food", "a", "2024-01-02")
    tracker.add_expense(800, "Eating out", "b", "2024-01-03")
    tracker.add_expense(500, "Piggy bank", "Japan", "2024-01-04")
    out, rows = summary("2024", "1")
    assert "Total Expenses: $2,800.00" in out
    assert "Remaining Budget: $700.00" in out
    assert rows == [
        ("Needs", "$2,000.00", "57.1%", "50%", "$250.00 over"),
        ("  Food", "$2,000.00", "57.1%"),
        ("Wants", "$800.00", "22.9%", "30%", "$250.00 left"),
        ("  Eating out", "$800.00", "22.9%"),
        ("Savings", "$700.00", "20.0%", "20%", "on target"),
        ("  Remaining budget", "$700.00", "20.0%"),
    ]


def test_piggy_bank_purchases_are_left_out_of_the_budget(tracker, summary):
    tracker.piggy_bank.set_balance(3000)
    tracker.set_salary(1000, "2024", "1")
    tracker.add_expense(100, "Food", "a", "2024-01-02")
    tracker.add_expense(2500, "Eating out", "Flights", "2024-01-03", from_piggy_bank=True)
    out, rows = summary("2024", "1")
    assert "Total Expenses: $100.00" in out
    assert "Remaining Budget: $900.00" in out
    assert rows[2:] == [
        ("Wants", "$0.00", "0.0%", "30%", "$300.00 left"),
        ("Savings", "$900.00", "90.0%", "20%", "$700.00 above"),
        ("  Remaining budget", "$900.00", "90.0%"),
    ]


def test_deposits_using_up_the_salary_show_only_expense_shares(tracker, summary):
    tracker.set_salary(500, "2024", "1")
    tracker.add_expense(500, "Piggy bank", "Japan", "2024-01-02")
    tracker.add_expense(30, "Food", "a", "2024-01-03")
    tracker.add_expense(10, "Eating out", "b", "2024-01-04")
    out, rows = summary("2024", "1")
    assert "Remaining Budget: -$40.00" in out
    assert "Goal" not in out
    assert rows[:2] == [("Needs", "$30.00", "75.0%"), ("  Food", "$30.00", "75.0%")]


def piggy_bank_section(out):
    _, found, section = out.partition("\nPiggy bank:\n")
    return section.splitlines() if found else None


def test_piggy_bank_section_shows_the_month_and_current_balance(make_tracker, summary):
    make_tracker().piggy_bank.set_balance(3000)
    make_tracker().add_expense(500, "Piggy bank", "Japan", "2024-01-02")
    make_tracker().add_expense(2500, "Food", "Flights", "2024-01-03", from_piggy_bank=True)
    make_tracker().add_expense(200, "Piggy bank", "Japan", "2024-02-02")
    out, _ = summary("2024", "1")
    assert piggy_bank_section(out) == [
        "Deposited: $500.00",
        "Spent: $2,500.00",
        "Balance: $1,200.00",
    ]


def test_piggy_bank_section_adds_up_a_whole_year(make_tracker, summary):
    make_tracker().add_expense(500, "Piggy bank", "Japan", "2023-01-02")
    make_tracker().add_expense(300, "Piggy bank", "Japan", "2023-02-02")
    make_tracker().add_expense(100, "Food", "Train", "2023-03-02", from_piggy_bank=True)
    out, _ = summary("2023")
    assert piggy_bank_section(out) == [
        "Deposited: $800.00",
        "Spent: $100.00",
        "Balance: $700.00",
    ]


def test_piggy_bank_section_is_hidden_without_activity_or_balance(tracker, summary):
    tracker.add_expense(30, "Food", "a", "2024-01-02")
    assert piggy_bank_section(summary("2024", "1")[0]) is None
    tracker.piggy_bank.set_balance(50)
    assert piggy_bank_section(summary("2024", "1")[0]) == [
        "Deposited: $0.00",
        "Spent: $0.00",
        "Balance: $50.00",
    ]


def test_unsaved_months_leave_automatic_deposits_out(make_tracker, tracker, summary, fixed_now):
    tracker.subscriptions_manager.add_subscription(300, "Piggy bank", "Japan", "2024-01-01")
    tracker.set_salary(4000, "2024", "1")  # Saves January, so its deposit counts
    out, _ = summary("2024")
    # February and March are not saved, so only January's deposit counts
    assert "No saved data for 2024-02 to 2024-03. Only subscription" in out
    assert "Automatic deposits for 2024-02 to 2024-03 are left out" in out
    assert piggy_bank_section(out) == [
        "Deposited: $300.00",
        "Spent: $0.00",
        "Balance: $300.00",
    ]
    assert make_tracker().piggy_bank.balance == 300


def test_unsaved_month_summary_warns_and_leaves_deposits_out_of_goals(tracker, summary, fixed_now):
    tracker.subscriptions_manager.add_subscription(300, "Piggy bank", "Japan", "2024-01-01")
    tracker.subscriptions_manager.add_subscription(100, "Food", "Box", "2024-01-01")
    out, _ = summary("2024", "2")
    assert "No saved data for 2024-02. Only subscription" in out
    assert "Automatic deposits for 2024-02 are left out" in out
    assert "Total Expenses: $100.00" in out
    assert piggy_bank_section(out) is None
    assert tracker.piggy_bank.balance == 0


def test_saved_month_summary_has_no_missing_data_warning(tracker, summary, fixed_now):
    tracker.add_expense(30, "Food", "a", "2024-02-02")
    out, _ = summary("2024", "2")
    assert "Warning" not in out
