from datetime import datetime

import pytest

import storage
from errors import ExCalError


def balance(make_tracker, capsys):
    """The balance a fresh run of the app reports."""
    capsys.readouterr()
    make_tracker().piggy_bank.print_balance()
    return capsys.readouterr().out.strip()


def fail(*args):
    raise OSError("disk full")


def test_piggy_bank_is_a_built_in_category(tracker, capsys):
    tracker.category_manager.print_categories()
    assert "- Piggy bank (piggy bank)" in capsys.readouterr().out

    tracker.add_expense(5, "piggy", "Japan", "2024-01-02")
    assert "✓ Added $5.00 to Piggy bank" in capsys.readouterr().out
    with pytest.raises(ExCalError, match="Did you mean Piggy bank"):
        tracker.add_expense(5, "Piggy bnk", "Japan", "2024-01-02")


def test_balance_is_zero_when_nothing_is_stored(make_tracker, capsys):
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_deposits_add_to_the_balance_across_runs(make_tracker, capsys):
    make_tracker().add_expense(500, "Piggy bank", "Japan", "2024-01-02")
    make_tracker().add_expense(250.5, "piggy", "Japan", "2024-02-02")
    make_tracker().add_expense(40, "Food", "lunch", "2024-02-03")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $750.50"


def test_deleting_a_deposit_takes_it_out_even_below_zero(make_tracker, capsys):
    tracker = make_tracker()
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.add_expense(500, "Piggy bank", "Japan", "2024-01-03")
    tracker.piggy_bank.set_balance(100)

    make_tracker().delete_expense(1, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: -$400.00"
    make_tracker().delete_expense(0, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: -$400.00"


def test_set_overwrites_the_balance_and_confirms_it(make_tracker, capsys):
    make_tracker().add_expense(500, "Piggy bank", "Japan", "2024-01-03")
    make_tracker().piggy_bank.set_balance(2000)
    assert "✓ Piggy bank balance set from $500.00 to $2,000.00" in capsys.readouterr().out
    make_tracker().piggy_bank.set_balance(0)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_set_refuses_a_negative_balance(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(10)
    with pytest.raises(ExCalError, match="0 or more"):
        make_tracker().piggy_bank.set_balance(-1)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $10.00"


@pytest.mark.parametrize("content", [b"", b"[]", b'{"balance": "5"}', b"{}", b"\xff"])
def test_corrupt_balance_is_never_overwritten(make_tracker, data_dir, content):
    path = data_dir / "piggybank.json"
    path.write_bytes(content)
    tracker = make_tracker()

    with pytest.raises(ExCalError, match="corrupt and was left unchanged"):
        tracker.piggy_bank.print_balance()
    with pytest.raises(ExCalError, match="corrupt and was left unchanged"):
        tracker.piggy_bank.set_balance(5)
    assert path.read_bytes() == content
    tracker.add_expense(5, "Food", "lunch", "2024-01-02")  # Other commands still work


def test_deposits_are_listed_with_expenses(tracker, capsys):
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.add_expense(500, "Piggy bank", "Japan", "2024-01-03")
    capsys.readouterr()

    tracker.view_all_expenses("2024", "1")
    out = capsys.readouterr().out
    assert "Piggy bank" in out and "Japan" in out
    tracker.view_all_expenses("2024", "1", categories=["piggy"])
    out = capsys.readouterr().out
    assert "lunch" not in out
    assert "Total Expenses: $500.00" in out


# ── piggy bank purchases ──────────────────────────────────────────────────────


def test_a_purchase_takes_its_amount_out_of_the_balance(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(3000)
    make_tracker().add_expense(2500, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert "✓ Added $2,500.00 to Food on 2024-01-02, paid from the piggy bank" in capsys.readouterr().out
    assert balance(make_tracker, capsys) == "Piggy bank balance: $500.00"


def test_a_purchase_over_the_balance_is_refused_and_saves_nothing(make_tracker, data_dir, capsys):
    make_tracker().piggy_bank.set_balance(100)
    with pytest.raises(ExCalError, match=r"only \$100.00 in the piggy bank"):
        make_tracker().add_expense(100.01, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert not (data_dir / "2024-01").exists()
    assert balance(make_tracker, capsys) == "Piggy bank balance: $100.00"

    make_tracker().add_expense(100, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_a_deposit_cannot_be_paid_from_the_piggy_bank(make_tracker, data_dir, capsys):
    make_tracker().piggy_bank.set_balance(100)
    with pytest.raises(ExCalError, match="can't be paid from the piggy bank"):
        make_tracker().add_expense(5, "piggy", "Japan", "2024-01-02", from_piggy_bank=True)
    assert not (data_dir / "2024-01").exists()
    assert balance(make_tracker, capsys) == "Piggy bank balance: $100.00"


def test_deleting_a_purchase_gives_the_money_back(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(3000)
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    make_tracker().add_expense(2500, "Food", "Flights", "2024-01-03", from_piggy_bank=True)

    make_tracker().delete_expense(1, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $3,000.00"


def test_view_marks_purchases_under_their_real_category(tracker, capsys):
    tracker.piggy_bank.set_balance(3000)
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.add_expense(2500, "Food", "Flights", "2024-01-03", from_piggy_bank=True)
    tracker.add_expense(500, "Bills", "rent", "2024-01-04")
    capsys.readouterr()

    tracker.view_all_expenses("2024", "1", categories=["Food"])
    lines = capsys.readouterr().out.splitlines()
    [lunch] = [line for line in lines if "lunch" in line]
    [flights] = [line for line in lines if "Flights" in line]
    assert "piggy bank" not in lunch
    assert flights.endswith("Flights (paid from piggy bank)")
    assert "Total Expenses: $2,540.00" in lines


def test_view_shows_what_counts_against_the_budget_under_the_total(tracker, capsys):
    tracker.piggy_bank.set_balance(3000)
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.add_expense(200, "Piggy bank", "Japan", "2024-01-03")
    tracker.add_expense(2500, "Food", "Flights", "2024-01-04", from_piggy_bank=True)
    capsys.readouterr()

    tracker.view_all_expenses("2024", "1")
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2:] == ["Total Expenses: $2,740.00", "Budgeted: $40.00"]


def test_view_without_piggy_bank_rows_shows_only_the_total(tracker, capsys):
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    capsys.readouterr()
    tracker.view_all_expenses("2024", "1")
    out = capsys.readouterr().out
    assert out.rstrip().endswith("Total Expenses: $40.00")
    assert "Budgeted" not in out


def test_files_saved_before_purchases_existed_still_load(make_tracker, data_dir, capsys):
    (data_dir / "2024-01").write_text(
        '{"salary": 4000, "expenses": [{"amount": 40, "category": "Food", '
        '"description": "lunch", "date": "2024-01-02"}]}'
    )
    (data_dir / "subscriptions.json").write_text(
        '[{"amount": 98, "category": "Bills", "description": "Gym", "date": "2024-01-05"}]'
    )
    make_tracker().piggy_bank.set_balance(100)
    capsys.readouterr()

    make_tracker().set_salary(4000, "2024", "2")  # Saves February with the old subscription
    capsys.readouterr()
    make_tracker().view_all_expenses("2024", "2")
    out = capsys.readouterr().out
    assert "Gym" in out and "piggy bank" not in out
    make_tracker().view_all_expenses("2024", "1")
    out = capsys.readouterr().out
    assert "lunch" in out and "piggy bank" not in out
    make_tracker().delete_expense(0, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $100.00"


# ── automatic deposits ────────────────────────────────────────────────────────


@pytest.fixture
def automatic_deposit(make_tracker):
    make_tracker().subscriptions_manager.add_subscription(300, "Piggy bank", "Japan", "2023-12-10")


def test_first_save_of_a_month_adds_its_automatic_deposits_once(
    make_tracker, automatic_deposit, capsys
):
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"

    make_tracker().add_expense(10, "Food", "coffee", "2024-01-03")
    make_tracker().set_salary(5000, "2024", "1")
    make_tracker().delete_expense(1, "2024", "1")  # lunch, after the deposit
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"


def test_deleting_an_automatic_deposit_as_the_first_change_leaves_the_balance(
    make_tracker, automatic_deposit, capsys
):
    make_tracker().delete_expense(0, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"
    assert make_tracker().get_expenses(datetime(2024, 1, 1)) == []


def test_setting_a_salary_first_adds_the_automatic_deposits(
    make_tracker, automatic_deposit, capsys
):
    make_tracker().set_salary(5000, "2024", "2")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"


def test_unsaved_months_never_add_their_automatic_deposits(
    make_tracker, automatic_deposit, fixed_now, capsys
):
    tracker = make_tracker()
    tracker.view_all_expenses()
    tracker.view_summary()
    tracker.view_summary("2024")
    tracker.view_salary()
    assert "Japan" not in capsys.readouterr().out
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"
    assert not (make_tracker().data_folder / "2024-03").exists()


def test_changing_the_subscription_leaves_saved_months_and_the_balance(
    make_tracker, automatic_deposit, capsys
):
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    make_tracker().subscriptions_manager.update_subscription(
        0, 500, "Piggy bank", "Japan", "2023-12-10"
    )
    make_tracker().subscriptions_manager.delete_subscription(0)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"
    assert [e.amount for e in make_tracker().get_expenses(datetime(2024, 1, 1))] == [300, 40]

    make_tracker().add_expense(40, "Food", "lunch", "2024-02-02")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"


def test_a_failed_first_save_adds_the_automatic_deposits_on_the_next_one(
    make_tracker, automatic_deposit, monkeypatch, capsys
):
    tracker = make_tracker()
    with monkeypatch.context() as m:
        m.setattr(storage.os, "replace", fail)
        with pytest.raises(ExCalError, match="disk full"):
            tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"

    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"


def test_a_purchase_can_spend_its_months_automatic_deposit(
    make_tracker, automatic_deposit, capsys
):
    make_tracker().add_expense(300, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_a_refused_purchase_says_how_much_is_due_from_automatic_deposits(
    make_tracker, automatic_deposit, data_dir
):
    with pytest.raises(ExCalError) as refused:
        make_tracker().add_expense(301, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert str(refused.value) == (
        "Can't pay $301.00 from the piggy bank: the piggy bank has $0.00, "
        "plus $300.00 due from this month's automatic deposits"
    )
    assert not (data_dir / "2024-01").exists()


def test_a_hand_edited_deposit_counts_whatever_its_case(make_tracker, data_dir, capsys):
    (data_dir / "2024-01").write_text(
        '{"salary": 4000, "expenses": [{"amount": 500, "category": "piggy bank", '
        '"description": "Japan", "date": "2024-01-02"}]}'
    )
    make_tracker().piggy_bank.set_balance(500)
    make_tracker().view_summary("2024", "1")
    out = capsys.readouterr().out
    assert "Total Expenses: $0.00" in out
    assert "Deposited: $500.00" in out

    make_tracker().delete_expense(0, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"
