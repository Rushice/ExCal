"""The web app's month page."""

import pytest

pytestmark = pytest.mark.usefixtures("fixed_now")


@pytest.fixture
def march(make_tracker):
    """A tracker with a month that has everything in it."""
    tracker = make_tracker()
    tracker.piggy_bank.set_balance(1000)
    tracker.add_expense(1200, "Bills", "Rent", "2024-03-01")
    tracker.add_expense(80.5, "Food", "Feast", "2024-03-09", from_piggy_bank=True)
    tracker.add_expense(12.5, "Food", "Lunch", "2024-03-04")
    tracker.set_salary(4000)
    tracker.deposit(250)
    tracker.add_expense(7, "Food", "February snack", "2024-02-10")
    return tracker


def in_order(text, *parts):
    places = [text.index(part) for part in parts]
    return places == sorted(places)


def test_home_shows_everything_in_the_current_month(march, read_page):
    text = read_page("/")
    assert "March 2024" in text
    assert in_order(text, "Rent", "Feast", "Lunch")
    for part in ("1 Mar", "Bills", "$1,200.00", "9 Mar", "$80.50", "4 Mar", "$12.50"):
        assert part in text
    assert text.count("Paid from piggy bank") == 1
    assert "Total Expenses $1,293.00" in text
    assert "Budgeted $1,212.50" in text
    assert "Salary $4,000.00" in text
    assert "Piggy-banked $250.00" in text
    assert "snack" not in text and "No saved data" not in text


def test_a_month_without_piggy_bank_entries_leaves_those_figures_out(march, read_page):
    text = read_page("/month/2024-02")
    assert "February 2024" in text and "February snack" in text
    assert "Total Expenses $7.00" in text and "Salary $0.00" in text
    assert "Budgeted" not in text and "Piggy-banked" not in text


def test_a_saved_month_with_no_expenses_says_so(tracker, read_page):
    tracker.deposit(5)
    text = read_page("/")
    assert "No expenses recorded yet." in text and "Piggy-banked $5.00" in text
    assert "Total Expenses" not in text


def test_moving_between_months(client, march):
    page = client.get("/month/2024-01").text
    assert 'href="/month/2023-12"' in page and 'href="/month/2024-02"' in page
    jump = client.get("/month", params={"month": "2022-07"})
    assert (jump.status_code, jump.headers["location"]) == (303, "/month/2022-07")


def test_filtering_by_category_leaves_out_deposits(march, read_page):
    text = read_page("/?category=Food")
    assert "Feast" in text and "Lunch" in text and "Rent" not in text
    assert "Total Expenses $93.00" in text and "Budgeted $12.50" in text
    assert "Piggy-banked" not in text
    both = read_page("/month/2024-03?category=Food&category=bil")
    assert "Rent" in both and "Lunch" in both


def test_a_filter_that_matches_nothing_says_so(march, read_page):
    assert "No matching expenses." in read_page("/month/2024-02?category=Bills")


def test_sorting_in_both_directions(march, read_page):
    assert in_order(read_page("/?sort=amount"), "Lunch", "Feast", "Rent")
    assert in_order(read_page("/?sort=amount&reverse=true"), "Rent", "Feast", "Lunch")
    assert in_order(read_page("/?sort=&reverse=true"), "Lunch", "Feast", "Rent")


def test_the_filter_form_shows_what_is_in_use(march, read_page, read_tags):
    address = "/?category=foo&sort=amount&reverse=true"
    assert "Showing Food by amount, reversed" in read_page(address)
    checked = [(tag["name"], tag["value"]) for tag in read_tags(address, "input") if "checked" in tag]
    assert checked == [("category", "Food"), ("reverse", "true")]
    selected = [tag["value"] for tag in read_tags(address, "option") if "selected" in tag]
    assert selected == ["amount", "Food", "Food"]  # Then the category in each expense's edit form


@pytest.mark.parametrize(
    "address, message",
    [
        ("/?category=Fod", "Category Fod does not exist. Did you mean Food?"),
        ("/?sort=size", "Can't sort by 'size'"),
        ("/?reverse=maybe", "reverse"),
        ("/month/2024-13", "Invalid month '2024-13'. Use YYYY-MM"),
        ("/month?month=", "Invalid month ''. Use YYYY-MM"),
        ("/month", "Invalid month ''. Use YYYY-MM"),
    ],
)
def test_an_invalid_address_gets_a_readable_page(march, read_page, address, message):
    assert message in read_page(address, status=400)


def test_an_unsaved_month_lists_its_coming_subscriptions_and_stays_unsaved(
    tracker, read_page, month_is_saved
):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    text = read_page("/month/2024-04")
    assert "No saved data for 2024-04. Skipped because it is in the future." in text
    assert "April 2024 isn't saved yet" in text
    assert "30 Apr" in text and "Gym" in text and "$98.00" in text
    assert "Total Expenses" not in text
    read_page("/")
    assert not month_is_saved("2024", "4") and not month_is_saved()


def test_text_containing_html_is_shown_as_text(tracker, client, read_page):
    tracker.add_expense(1, "Food", "<script>alert('hi')</script> & <b>bold</b>")
    assert "<script>alert('hi')</script> & <b>bold</b>" in read_page("/")
    assert "<script>alert" not in client.get("/").text
    assert "<b>" not in client.get("/?category=<b>").text


def test_changes_made_elsewhere_show_on_the_next_load(make_tracker, client, read_page, tmp_path):
    assert "Tea" not in read_page("/")
    make_tracker().add_expense(3, "Food", "Tea")
    assert "Tea" in read_page("/")
    config = tmp_path / "config.toml"
    config.write_text(config.read_text().replace("'Food'", "'Groceries'"))
    assert "Groceries" in read_page("/")
