import pytest

from errors import ExCalError


def balance(make_tracker, capsys):
    """The balance a fresh run of the app reports."""
    capsys.readouterr()
    make_tracker().piggy_bank.print_balance()
    return capsys.readouterr().out.strip()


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
