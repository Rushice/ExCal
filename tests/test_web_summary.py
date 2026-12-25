"""The web app's summary pages, for a month and for a whole year."""

import re

import pytest

import main

pytestmark = pytest.mark.usefixtures("fixed_now")


@pytest.fixture
def march(make_tracker, tmp_path):
    """A tracker with a month that uses every part of a summary."""
    config = tmp_path / "config.toml"
    config.write_text(config.read_text() + "wants = ['Fun']\nsavings = ['Stocks']\n")
    tracker = make_tracker()
    tracker.piggy_bank.set_balance(3000)
    tracker.set_salary(4000)
    tracker.deposit(500)
    tracker.add_expense(1500, "Bills", "Rent")
    tracker.add_expense(300.25, "Food", "Groceries")
    tracker.add_expense(1200, "Fun", "Console")
    tracker.add_expense(100, "Stocks", "ETF")
    tracker.add_expense(2500, "Fun", "Flights", from_piggy_bank=True)
    return tracker


def test_a_month_is_compared_with_its_salary_and_goals(march, read_page):
    text = read_page("/summary/2024-03")
    assert "Summary for March 2024" in text
    for part in (
        "Total Expenses $3,100.25",
        "Salary $4,000.00",
        "Remaining Budget $399.75",
        "% of salary",
        "Needs Goal 50%: $50.25 over $1,800.25 51.4%",
        "Bills $1,500.00 42.9% Food $300.25 8.6%",
        "Wants Goal 30%: $150.00 over $1,200.00 34.3%",
        "Savings Goal 20%: $200.25 short $499.75 14.3%",
        "Stocks $100.00 2.9% Remaining budget $399.75 11.4%",
        "Piggy bank Deposited $500.00 Spent $2,500.00 Balance $1,000.00",
    ):
        assert part in text
    assert "Warning" not in text


def test_a_year_adds_up_its_saved_months(march, read_page):
    march.set_salary(1000, "2024", "1")
    text = read_page("/summary/2024")
    assert "Summary for 2024" in text
    assert "Total Expenses $3,100.25 Salary $5,000.00 Remaining Budget $1,399.75" in text
    assert "No saved data for 2024-02. Skipped because nothing is tracked there." in text


def test_without_a_salary_only_shares_of_the_expenses_are_shown(tracker, read_page):
    tracker.add_expense(30, "Food", "a")
    tracker.add_expense(10, "Bills", "b")
    text = read_page("/summary/2024-03")
    assert "Salary $0.00 Remaining Budget -$40.00" in text
    assert "% of expenses Needs $40.00 100.0% Food $30.00 75.0% Bills $10.00 25.0%" in text
    assert "Goal" not in text and "% of salary" not in text


def test_an_amount_equal_to_its_goal_is_on_target(tracker, read_page):
    tracker.set_salary(1000)
    tracker.add_expense(500, "Food", "a")
    assert "Needs Goal 50%: on target $500.00 50.0%" in read_page("/summary/2024-03")


def test_the_piggy_bank_is_left_out_if_it_is_unused(tracker, read_page):
    tracker.add_expense(30, "Food", "a")
    assert "Deposited" not in read_page("/summary/2024-03")  # "Piggy bank" is also a link
    tracker.piggy_bank.set_balance(50)
    assert "Piggy bank Deposited $0.00 Spent $0.00 Balance $50.00" in read_page("/summary/2024-03")


@pytest.mark.parametrize(
    "address, command",
    [
        ("/summary/2024-03", ["summary"]),
        ("/summary/2024-02", ["summary", "-m", "2"]),
        ("/summary/2024-01", ["summary", "-m", "1"]),
        ("/summary/2024-05", ["summary", "-m", "5"]),
        ("/summary/2024", ["summary", "-y", "2024"]),
        ("/summary/2023", ["summary", "-y", "2023"]),
    ],
)
def test_figures_and_warnings_match_the_cli(march, read_page, capsys, address, command):
    march.add_expense(33.33, "Food", "no salary", "2024-01-09")
    march.deposit(20, "2024", "1")
    main.main(command)
    printed = capsys.readouterr().out
    text = read_page(address)

    def figures(shown):
        return sorted(re.findall(r"-?\$[\d,.]+\d|-?[\d.]+%", shown))

    warnings = [line for line in printed.splitlines() if line.startswith("Warning: ")]
    assert figures(text) == figures(printed)
    assert text.count("Warning:") == len(warnings)
    assert all(warning in text for warning in warnings)


@pytest.mark.parametrize("period, name", [("2024-02", "February 2024"), ("2023", "2023")])
def test_a_period_with_nothing_recorded_says_so(march, read_page, period, name):
    text = read_page(f"/summary/{period}")
    assert f"No expenses recorded for {name}." in text
    assert "Total Expenses" not in text and "Deposited" not in text


def test_viewing_a_summary_never_saves_a_month(tracker, read_page, month_is_saved):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    for period in ("2024-03", "2024-02", "2024"):
        assert "$98.00" not in read_page(f"/summary/{period}")
    assert not month_is_saved("2024", "3") and not month_is_saved("2024", "2")


@pytest.mark.parametrize(
    "address, message",
    [
        ("/summary/2024-13", "Invalid month '2024-13'. Use YYYY-MM"),
        ("/summary/0999", "Invalid year '0999'. Use YYYY"),
        ("/summary/ 2024", "Invalid year ' 2024'. Use YYYY"),
        ("/summary/２０２４", "Invalid year '２０２４'. Use YYYY"),
        ("/summary/soon", "Invalid year 'soon'. Use YYYY"),
        ("/summary?period=", "Invalid year ''. Use YYYY"),
        ("/summary?period=2024-00", "Invalid month '2024-00'. Use YYYY-MM"),
    ],
)
def test_an_invalid_month_or_year_gets_a_readable_page(read_page, address, message):
    assert message in read_page(address, status=400)


def links(client, address):
    return re.findall(r'href="(/(?:month|summary)[^"]*)"', client.get(address).text)


@pytest.mark.parametrize(
    "period, beside",
    [
        ("2024-01", {"2023-12", "2024-02"}),
        ("2024", {"2023", "2025"}),
        ("1000", {"1001"}),
        ("9999", {"9998"}),
        ("9999-12", {"9999-11"}),
    ],
)
def test_moving_to_the_periods_beside_one(read_tags, period, beside):
    links = read_tags(f"/summary/{period}", "a")
    addresses = {link["href"] for link in links if link.get("rel") in ("prev", "next")}
    assert addresses == {f"/summary/{other}" for other in beside}


@pytest.mark.parametrize(
    "asked, address",
    [("?period=2022-07", "/summary/2022-07"), ("?period=2022", "/summary/2022"), ("", "/summary/2024-03")],
)
def test_jumping_to_a_period(client, asked, address):
    response = client.get(f"/summary{asked}")
    assert (response.status_code, response.headers["location"]) == (303, address)


def test_moving_between_a_month_its_summary_and_its_year(client):
    assert "/summary/2024-02" in links(client, "/month/2024-02")
    assert {"/month/2024-02", "/summary/2024"} <= set(links(client, "/summary/2024-02"))
    assert {"/summary/2024-01", "/summary/2024-12"} <= set(links(client, "/summary/2024"))


def test_a_category_containing_html_is_shown_as_text(make_tracker, client, tmp_path):
    config = tmp_path / "config.toml"
    config.write_text(config.read_text().replace("'Bills'", "'<b>Fun</b>'"))
    make_tracker().add_expense(1, "<b>Fun</b>", "x")
    page = client.get("/summary/2024-03").text
    assert "&lt;b&gt;Fun&lt;/b&gt;" in page and "<b>" not in page
