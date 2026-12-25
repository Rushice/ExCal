from datetime import datetime

import pytest

from errors import ExCalError
from printing import (
    print_added_expense,
    print_balance,
    print_balance_change,
    print_categories,
    print_deposit,
    print_deposits_change,
    print_expense_list,
)


def balance(make_tracker, capsys):
    """The balance a fresh run of the app reports."""
    capsys.readouterr()
    print_balance(make_tracker().piggy_bank.balance)
    return capsys.readouterr().out.strip()


def test_piggy_bank_is_not_a_category(tracker, capsys):
    print_categories(tracker.category_manager.categories)
    assert "Piggy bank" not in capsys.readouterr().out
    with pytest.raises(ExCalError, match="Category Piggy bank does not exist"):
        tracker.add_expense(5, "Piggy bank", "Japan", "2024-01-02")


def test_balance_is_zero_when_nothing_is_stored(make_tracker, capsys):
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_deposits_add_to_the_month_and_the_balance_across_runs(make_tracker, capsys):
    print_deposit(make_tracker().deposit(500, "2024", "1"))
    assert "✓ Deposited $500.00 into the piggy bank for 2024-01. Deposited this month: $500.00" in (
        capsys.readouterr().out
    )
    make_tracker().deposit(250.5, "2024", "1")
    make_tracker().deposit(100, "2024", "2")
    make_tracker().add_expense(40, "Food", "lunch", "2024-02-03")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $850.50"
    assert make_tracker().get_deposits(datetime(2024, 1, 1)) == 750.5
    assert make_tracker().get_deposits(datetime(2024, 2, 1)) == 100
    # A deposit is not an expense or a salary
    assert make_tracker().get_expenses(datetime(2024, 1, 1)) == []
    assert make_tracker().get_salary(datetime(2024, 1, 1)) == 0


def test_deposit_defaults_to_this_month(make_tracker, fixed_now, capsys):
    print_deposit(make_tracker().deposit(20))
    assert "for 2024-03." in capsys.readouterr().out
    assert make_tracker().get_deposits(datetime(2024, 3, 1)) == 20


def test_a_negative_deposit_takes_money_back_out(make_tracker, capsys):
    make_tracker().deposit(500, "2024", "1")
    print_deposit(make_tracker().deposit(-200, "2024", "1"))
    assert "✓ Took $200.00 out of the piggy bank for 2024-01. Deposited this month: $300.00" in (
        capsys.readouterr().out
    )
    assert balance(make_tracker, capsys) == "Piggy bank balance: $300.00"


def test_a_negative_deposit_never_takes_the_month_below_zero(make_tracker, capsys):
    make_tracker().deposit(200, "2024", "1")
    make_tracker().piggy_bank.set_balance(1000)
    with pytest.raises(ExCalError, match=r"Can't take \$300.00 out of 2024-01's deposits: only \$200.00"):
        make_tracker().deposit(-300, "2024", "1")
    assert make_tracker().get_deposits(datetime(2024, 1, 1)) == 200
    assert balance(make_tracker, capsys) == "Piggy bank balance: $1,000.00"


def test_taking_a_deposit_out_can_leave_the_balance_below_zero(make_tracker, capsys):
    make_tracker().deposit(500, "2024", "1")
    make_tracker().piggy_bank.set_balance(100)
    make_tracker().deposit(-500, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: -$400.00"


@pytest.mark.parametrize("amount", [0, 0.001, float("nan"), float("inf")])
def test_unusable_deposits_are_refused(make_tracker, month_is_saved, amount):
    with pytest.raises(ExCalError, match="Amount must be"):
        make_tracker().deposit(amount, "2024", "1")
    assert not month_is_saved("2024", "1")


def test_setting_deposits_moves_the_balance_by_the_difference(make_tracker, capsys):
    make_tracker().deposit(500, "2024", "1")
    print_deposits_change(make_tracker().set_deposits(200, "2024", "1"))
    assert "✓ Deposits set from $500.00 to $200.00 for 2024-01" in capsys.readouterr().out
    assert balance(make_tracker, capsys) == "Piggy bank balance: $200.00"
    make_tracker().set_deposits(350, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $350.00"
    make_tracker().set_deposits(0, "2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_setting_deposits_refuses_a_negative_total(make_tracker, capsys):
    make_tracker().deposit(500, "2024", "1")
    with pytest.raises(ExCalError, match="0 or more"):
        make_tracker().set_deposits(-1, "2024", "1")
    assert make_tracker().get_deposits(datetime(2024, 1, 1)) == 500


def test_a_failed_save_leaves_the_deposits_and_balance(make_tracker, break_saves, capsys):
    make_tracker().deposit(500, "2024", "1")
    tracker = make_tracker()
    break_saves()
    with pytest.raises(ExCalError, match="disk full"):
        tracker.deposit(100, "2024", "1")
    with pytest.raises(ExCalError, match="disk full"):
        tracker.set_deposits(100, "2024", "1")
    for run in (tracker, make_tracker()):
        assert run.get_deposits(datetime(2024, 1, 1)) == 500
    assert balance(make_tracker, capsys) == "Piggy bank balance: $500.00"


def test_set_overwrites_the_balance_and_confirms_it(make_tracker, capsys):
    make_tracker().deposit(500, "2024", "1")
    print_balance_change(make_tracker().piggy_bank.set_balance(2000))
    assert "✓ Piggy bank balance set from $500.00 to $2,000.00" in capsys.readouterr().out
    make_tracker().piggy_bank.set_balance(0)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_set_refuses_a_negative_balance(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(10)
    with pytest.raises(ExCalError, match="0 or more"):
        make_tracker().piggy_bank.set_balance(-1)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $10.00"


def test_view_shows_the_months_deposits_under_the_table(tracker, capsys):
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.deposit(500, "2024", "1")
    tracker.deposit(200, "2024", "2")
    capsys.readouterr()

    print_expense_list(tracker.view_all_expenses("2024", "1"))
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2:] == ["Total Expenses: $40.00", "Piggy-banked: $500.00"]
    print_expense_list(tracker.view_all_expenses("2024"))
    assert capsys.readouterr().out.splitlines()[-1] == "Piggy-banked: $700.00"


def test_view_shows_deposits_in_a_month_with_no_expenses(tracker, capsys):
    tracker.deposit(500, "2024", "1")
    capsys.readouterr()
    print_expense_list(tracker.view_all_expenses("2024", "1"))
    assert capsys.readouterr().out.splitlines()[-2:] == [
        "No expenses recorded yet.",
        "Piggy-banked: $500.00",
    ]


@pytest.mark.parametrize(
    "filters",
    [{"categories": ["Food"]}, {"from_date": "2024-01-01", "to_date": "2024-01-31"}],
)
def test_filtered_views_leave_deposits_out(tracker, capsys, filters):
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.deposit(500, "2024", "1")
    capsys.readouterr()
    print_expense_list(tracker.view_all_expenses(**filters))
    assert "Piggy-banked" not in capsys.readouterr().out


# ── piggy bank purchases ──────────────────────────────────────────────────────


def test_a_purchase_takes_its_amount_out_of_the_balance(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(3000)
    print_added_expense(
        make_tracker().add_expense(2500, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    )
    assert "✓ Added $2,500.00 to Food on 2024-01-02, paid from the piggy bank" in capsys.readouterr().out
    assert balance(make_tracker, capsys) == "Piggy bank balance: $500.00"


def test_a_piggy_bank_purchase_over_the_balance_is_refused_and_saves_nothing(make_tracker, month_is_saved, capsys):
    make_tracker().piggy_bank.set_balance(100)
    with pytest.raises(ExCalError, match=r"only \$100.00 in the piggy bank"):
        make_tracker().add_expense(100.01, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert not month_is_saved("2024", "1")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $100.00"

    make_tracker().add_expense(100, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $0.00"


def test_deleting_a_purchase_gives_the_money_back(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(3000)
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    make_tracker().add_expense(2500, "Food", "Flights", "2024-01-03", from_piggy_bank=True)

    make_tracker().delete_expense(2)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $3,000.00"


def test_view_marks_purchases_under_their_real_category(tracker, capsys):
    tracker.piggy_bank.set_balance(3000)
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.add_expense(2500, "Food", "Flights", "2024-01-03", from_piggy_bank=True)
    tracker.add_expense(500, "Bills", "rent", "2024-01-04")
    capsys.readouterr()

    print_expense_list(tracker.view_all_expenses("2024", "1", categories=["Food"]))
    lines = capsys.readouterr().out.splitlines()
    [lunch] = [line for line in lines if "lunch" in line]
    [flights] = [line for line in lines if "Flights" in line]
    assert "piggy bank" not in lunch
    assert flights.endswith("Flights (paid from piggy bank)")
    assert "Total Expenses: $2,540.00" in lines


def test_view_shows_what_counts_against_the_budget_under_the_total(tracker, capsys):
    tracker.piggy_bank.set_balance(3000)
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    tracker.deposit(200, "2024", "1")
    tracker.add_expense(2500, "Food", "Flights", "2024-01-04", from_piggy_bank=True)
    capsys.readouterr()

    print_expense_list(tracker.view_all_expenses("2024", "1"))
    lines = capsys.readouterr().out.splitlines()
    assert lines[-3:] == ["Total Expenses: $2,540.00", "Budgeted: $40.00", "Piggy-banked: $200.00"]


def test_view_without_piggy_bank_rows_shows_only_the_total(tracker, capsys):
    tracker.add_expense(40, "Food", "lunch", "2024-01-02")
    capsys.readouterr()
    print_expense_list(tracker.view_all_expenses("2024", "1"))
    out = capsys.readouterr().out
    assert out.rstrip().endswith("Total Expenses: $40.00")
    assert "Budgeted" not in out


@pytest.mark.parametrize(
    "save",
    [
        lambda t: t.add_expense(40, "Food", "Flights", "2024-01-02", from_piggy_bank=True),
        lambda t: t.deposit(40, "2024", "1"),
        lambda t: t.set_deposits(40, "2024", "1"),
    ],
)
def test_a_failed_balance_update_saves_nothing_else(
    make_tracker, month_is_saved, break_saves, capsys, save
):
    make_tracker().piggy_bank.set_balance(100)
    make_tracker().subscriptions_manager.add_subscription(98, "Bills", "Gym", "2023-07-05")
    break_saves("piggy_bank")
    with pytest.raises(ExCalError, match="disk full"):
        save(make_tracker())
    assert not month_is_saved("2024", "1")
    assert make_tracker().get_expenses(datetime(2024, 1, 1)) == []
    assert balance(make_tracker, capsys) == "Piggy bank balance: $100.00"


def test_a_piggy_bank_purchase_stays_if_its_money_cannot_be_put_back(make_tracker, break_saves, capsys):
    make_tracker().piggy_bank.set_balance(100)
    make_tracker().add_expense(40, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    break_saves("piggy_bank")
    with pytest.raises(ExCalError, match="disk full"):
        make_tracker().delete_expense(1)
    assert [e.description for e in make_tracker().get_expenses(datetime(2024, 1, 1))] == ["Flights"]
    assert balance(make_tracker, capsys) == "Piggy bank balance: $60.00"


def purchase(make_tracker, amount=40.0, left=60.0):
    """Buy something from the piggy bank, leaving some money in it."""
    make_tracker().deposit(1000, "2024", "1")
    make_tracker().piggy_bank.set_balance(amount + max(left, 0))
    make_tracker().add_expense(amount, "Food", "Flights", "2024-01-02", from_piggy_bank=True)
    if left < 0:  # Only taking a deposit back out can do this
        make_tracker().deposit(left, "2024", "1")


@pytest.mark.parametrize(
    "amount, left, new_amount, new_balance",
    [
        (40, 60, 55.5, "$44.50"),
        (40, 60, 10, "$90.00"),
        (40, 60, 100, "$0.00"),  # The increase is all that has to fit in the balance
        (0.1, 0.2, 0.3, "$0.00"),
        (40, -50, 30, "-$40.00"),
        (40, -50, 40, "-$50.00"),
    ],
)
def test_editing_a_purchase_moves_the_balance_by_the_difference(
    make_tracker, capsys, amount, left, new_amount, new_balance
):
    purchase(make_tracker, amount, left)
    edited = make_tracker().edit_expense(1, amount=new_amount)
    [saved] = make_tracker().get_expenses(datetime(2024, 1, 1))
    assert edited == saved
    assert (saved.amount, saved.from_piggy_bank) == (new_amount, True)
    assert balance(make_tracker, capsys) == f"Piggy bank balance: {new_balance}"


@pytest.mark.parametrize(
    "left, message",
    [
        (60, "Can't pay $60.01 more from the piggy bank: there is only $60.00 in the piggy bank"),
        (-50, "Can't pay $60.01 more from the piggy bank: there is only -$50.00 in the piggy bank"),
    ],
)
def test_an_increase_over_the_balance_is_refused_and_saves_nothing(
    make_tracker, month_is_saved, capsys, left, message
):
    purchase(make_tracker, left=left)
    with pytest.raises(ExCalError) as error:
        make_tracker().edit_expense(1, amount=100.01, description="lost", date="2024-02-01")
    assert str(error.value) == message
    [saved] = make_tracker().get_expenses(datetime(2024, 1, 1))
    assert (saved.amount, saved.description) == (40, "Flights")
    assert not month_is_saved("2024", "2")
    assert balance(make_tracker, capsys).endswith(f" {'-' if left < 0 else ''}${abs(left)}.00")


def test_other_edits_of_a_purchase_leave_a_negative_balance_alone(make_tracker, capsys):
    purchase(make_tracker, left=-50)
    make_tracker().edit_expense(1, category="Bills", description="Hotel", date="2024-02-01")
    [saved] = make_tracker().get_expenses(datetime(2024, 2, 1))
    assert (saved.category, saved.description, saved.from_piggy_bank) == ("Bills", "Hotel", True)
    assert balance(make_tracker, capsys) == "Piggy bank balance: -$50.00"


def test_editing_any_other_expense_leaves_the_balance_alone(make_tracker, capsys):
    make_tracker().piggy_bank.set_balance(10)
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    make_tracker().edit_expense(1, amount=400)
    assert balance(make_tracker, capsys) == "Piggy bank balance: $10.00"


def test_an_edited_purchase_stays_as_it_was_if_the_balance_cannot_be_saved(
    make_tracker, month_is_saved, break_saves, capsys
):
    purchase(make_tracker)
    break_saves("piggy_bank")
    with pytest.raises(ExCalError, match="disk full"):
        make_tracker().edit_expense(1, amount=50, date="2024-02-01")
    [saved] = make_tracker().get_expenses(datetime(2024, 1, 1))
    assert saved.amount == 40
    assert not month_is_saved("2024", "2")
    assert balance(make_tracker, capsys) == "Piggy bank balance: $60.00"


def test_the_balance_and_deposits_come_from_one_moment(make_tracker, fixed_now, monkeypatch):
    make_tracker().deposit(40)
    tracker, other = make_tracker(), make_tracker()

    def save_between_reads(name):
        read = getattr(tracker.store, name)

        def read_then_save(*args):
            value = read(*args)
            monkeypatch.setattr(tracker.store, name, read)
            other.deposit(5)
            return value

        monkeypatch.setattr(tracker.store, name, read_then_save)

    # Whichever is read first, the other must not include what is saved after it
    for name, total in (("get_balance", 40), ("get_deposits", 45)):
        save_between_reads(name)
        view = tracker.view_piggy_bank()
        assert (view.month, view.balance, view.deposited) == ("2024-03", total, total)
    assert tracker.view_piggy_bank().balance == 50
