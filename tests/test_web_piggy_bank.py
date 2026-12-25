"""The web app's piggy bank page."""

import pytest

from printing import print_balance

pytestmark = pytest.mark.usefixtures("fixed_now")


def test_the_balance_and_this_months_deposits(tracker, read_page):
    tracker.piggy_bank.set_balance(1000)
    tracker.deposit(200, "2024", "2")
    tracker.deposit(250.5)
    tracker.deposit(50)
    text = read_page("/piggybank")
    assert "Balance $1,500.50" in text
    assert "Deposited in March 2024 $300.50" in text


def test_a_negative_balance_is_shown_as_in_the_cli(make_tracker, read_page, capsys):
    tracker = make_tracker()
    tracker.deposit(1500)
    tracker.add_expense(1400, "Food", "Feast", from_piggy_bank=True)
    tracker.set_deposits(100)
    print_balance(make_tracker().piggy_bank.balance)
    assert capsys.readouterr().out == "Piggy bank balance: -$1,300.00\n"
    text = read_page("/piggybank")
    assert "Balance -$1,300.00" in text and "Deposited in March 2024 $100.00" in text


def test_an_unused_piggy_bank_shows_zeros_and_never_saves_the_month(read_page, month_is_saved):
    text = read_page("/piggybank")
    assert "Balance $0.00" in text and "Deposited in March 2024 $0.00" in text
    assert not month_is_saved()
