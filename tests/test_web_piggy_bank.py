"""The web app's piggy bank page."""

import pytest

from conftest import read_form, visible_text
from printing import print_balance

pytestmark = pytest.mark.usefixtures("fixed_now")

DEPOSIT, DEPOSITS, BALANCE = "add-deposit", "set-deposits", "set-balance"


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


# ── choosing the month ────────────────────────────────────────────────────────


def test_choosing_another_month_for_deposits(tracker, client, read_page):
    tracker.deposit(200, "2024", "2")
    text = read_page("/piggybank/2024-02")
    assert "Balance $200.00" in text and "Deposited in February 2024 $200.00" in text
    page = client.get("/piggybank").text
    assert 'href="/piggybank/2024-02"' in page and 'href="/piggybank/2024-04"' in page
    jump = client.get("/piggybank", params={"month": "2022-07"})
    assert (jump.status_code, jump.headers["location"]) == (303, "/piggybank/2022-07")


@pytest.mark.parametrize("address", ["/piggybank/2024-13", "/piggybank?month=", "/piggybank/x"])
def test_an_invalid_month_gets_a_readable_page(read_page, address):
    assert "Use YYYY-MM" in read_page(address, status=400)


# ── deposits ──────────────────────────────────────────────────────────────────


def form_fields(response, form_id):
    return read_form(response.text, form_id)[2]


@pytest.fixture
def send(client, submit):
    """Open the page for a month and send one of its forms."""

    def send(form_id, month="2024-03", **typed):
        return submit(client.get(f"/piggybank/{month}").text, form_id, **typed)

    return send


@pytest.fixture
def saved(make_tracker):
    """The balance and a month's deposits that a fresh run finds."""

    def read(month="2024-03"):
        view = make_tracker().view_piggy_bank(month)
        return view.balance, view.deposited

    return read


def test_depositing_adds_to_the_month_and_the_balance(tracker, client, submit, saved):
    tracker.deposit(50)
    page = client.get("/piggybank").text
    response = submit(page, DEPOSIT, amount="100.50")
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Deposited $100.50 into the piggy bank for 2024-03. Deposited this month: $150.50" in text
    assert "Balance $150.50" in text and "Deposited in March 2024 $150.50" in text
    assert saved() == (150.5, 150.5)
    # The form that comes back is empty and new
    old, new = read_form(page, DEPOSIT)[2], form_fields(response, DEPOSIT)
    assert new.pop("token") != old.pop("token")
    assert new == old == {"amount": ""}


def test_depositing_in_another_month(tracker, send, saved, month_is_saved):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    text = visible_text(send(DEPOSIT, "2024-02", amount="100").text)
    assert "Deposited in February 2024 $100.00" in text
    assert saved("2024-02") == (100, 100) and saved("2024-03") == (100, 0)
    assert month_is_saved("2024", "2") and not month_is_saved()


@pytest.mark.parametrize(
    "typed",
    [
        {"amount": "-30"},
        # A phone's keypad may have no minus key
        {"amount": "30", "take_out": "true"},
        {"amount": "-30", "take_out": "true"},
    ],
)
def test_taking_a_mistaken_deposit_back_out(tracker, send, saved, typed):
    tracker.deposit(100)
    response = send(DEPOSIT, **typed)
    text = visible_text(response.text)
    assert "✓ Took $30.00 out of the piggy bank for 2024-03. Deposited this month: $70.00" in text
    assert saved() == (70, 70)
    assert "take_out" not in form_fields(response, DEPOSIT)


def test_the_page_says_how_to_take_a_deposit_back_out(read_page):
    assert "Take this back out, to undo a mistaken deposit" in read_page("/piggybank")


@pytest.mark.parametrize(
    "typed, message",
    [
        ({"amount": "abc"}, "Invalid amount 'abc'. Use a number, such as 12.50"),
        ({"amount": ""}, "Invalid amount ''"),
        ({"amount": "0"}, "Amount must be at least 0.01"),
        ({"amount": "nan", "take_out": "true"}, "Amount must be a finite number"),
        (
            {"amount": "30", "take_out": "true"},
            "Can't take $30.00 out of 2024-03's deposits: only $0.00 was deposited",
        ),
    ],
)
def test_a_refused_deposit_keeps_what_was_typed(client, submit, month_is_saved, typed, message):
    page = client.get("/piggybank").text
    response = submit(page, DEPOSIT, **typed)
    assert response.status_code == 422
    assert message in visible_text(response.text)
    assert form_fields(response, DEPOSIT) == read_form(page, DEPOSIT)[2] | typed
    assert not month_is_saved()
    assert submit(response.text, DEPOSIT, amount="5", take_out=None).status_code == 200


@pytest.mark.parametrize("second", ["100", "99", "abc"])
def test_sending_a_deposit_again_saves_it_once(client, submit, saved, second):
    page = client.get("/piggybank").text
    submit(page, DEPOSIT, amount="100")
    response = submit(page, DEPOSIT, amount=second)
    assert response.status_code == 200
    assert "This form was already saved" in response.text and "Balance $100.00" in (
        visible_text(response.text)
    )
    assert saved() == (100, 100)
    submit(response.text, DEPOSIT, amount="100")
    assert saved() == (200, 200)


def test_a_deposit_can_be_sent_again_after_a_failed_save(
    tracker, client, submit, saved, break_saves, repair_saves
):
    page = client.get("/piggybank").text
    break_saves("piggy_bank")
    response = submit(page, DEPOSIT, amount="100")
    assert response.status_code == 500 and "disk full" in response.text
    assert saved() == (0, 0)
    repair_saves()
    assert submit(response.text, DEPOSIT).status_code == 200
    assert saved() == (100, 100)


@pytest.mark.parametrize("token", [None, "", "short"])
def test_a_deposit_without_a_usable_token_saves_nothing(send, month_is_saved, token):
    assert send(DEPOSIT, amount="100", token=token).status_code == 400
    assert not month_is_saved()


# ── corrections ───────────────────────────────────────────────────────────────


def test_correcting_a_months_deposits_moves_the_balance_by_the_difference(tracker, send, saved):
    tracker.piggy_bank.set_balance(1000)
    tracker.deposit(500, "2024", "2")
    response = send(DEPOSITS, "2024-02", amount="400")
    text = visible_text(response.text)
    assert "✓ Deposits set from $500.00 to $400.00 for 2024-02" in text
    assert "Balance $1,400.00" in text and "Deposited in February 2024 $400.00" in text
    assert form_fields(response, DEPOSITS) == {"amount": ""}
    assert saved("2024-02") == (1400, 400)


def test_setting_the_balance_saves_no_month(tracker, send, saved, month_is_saved):
    tracker.deposit(500, "2024", "2")
    response = send(BALANCE, "2024-03", amount="2000")
    text = visible_text(response.text)
    assert "✓ Piggy bank balance set from $500.00 to $2,000.00" in text
    assert "Balance $2,000.00" in text and "Deposited in March 2024 $0.00" in text
    assert form_fields(response, BALANCE) == {"amount": ""}
    assert saved("2024-02") == (2000, 500)
    assert not month_is_saved()


def test_correcting_deposits_saves_the_month_with_its_subscriptions(tracker, send, make_tracker):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    send(DEPOSITS, amount="0")
    assert [e.description for e in make_tracker().view_month("2024-03").expenses.rows] == ["Gym"]


@pytest.mark.parametrize("form_id", [DEPOSITS, BALANCE])
def test_a_correction_can_be_repeated(tracker, client, submit, saved, form_id):
    tracker.deposit(500)
    page = client.get("/piggybank").text
    for _ in range(2):
        assert submit(page, form_id, amount="400").status_code == 200
    assert saved()[0] == 400


@pytest.mark.parametrize("form_id", [DEPOSITS, BALANCE])
@pytest.mark.parametrize(
    "typed, message", [("abc", "Invalid amount 'abc'"), ("-1", "Amount must be 0 or more")]
)
def test_a_refused_correction_keeps_what_was_typed(send, month_is_saved, form_id, typed, message):
    response = send(form_id, amount=typed)
    assert response.status_code == 422 and message in visible_text(response.text)
    assert form_fields(response, form_id) == {"amount": typed}
    assert not month_is_saved()


# ── every change ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("form_id", [DEPOSIT, DEPOSITS, BALANCE])
def test_a_change_from_another_site_saves_nothing(tracker, client, submit, saved, form_id):
    tracker.deposit(500)
    page = client.get("/piggybank").text
    client.headers["Origin"] = "http://evil.example"
    assert submit(page, form_id, amount="100").status_code == 403
    assert saved() == (500, 500)


@pytest.mark.parametrize(
    "method, address",
    [
        ("POST", "/months/2024-13/deposits"),
        ("PUT", "/months/2024-13/deposits"),
        ("PUT", "/piggybank/balance?month=2024-13"),
    ],
)
def test_a_change_for_an_invalid_month_saves_nothing(client, saved, method, address):
    data = {"amount": "100", "token": "x" * 20}
    response = client.request(method, address, data=data)
    assert response.status_code == 422 and "Invalid month '2024-13'" in visible_text(response.text)
    assert saved() == (0, 0)
