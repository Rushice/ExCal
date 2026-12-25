"""The web app's subscriptions page."""

import re

import pytest

pytestmark = pytest.mark.usefixtures("fixed_now")


def test_every_subscription_is_listed_as_in_the_cli(tracker, read_page):
    tracker.subscriptions_manager.add_subscription(1098.5, "Bills", "Rent", "2023-01-31")
    tracker.subscriptions_manager.add_subscription(9, "Food", "Tea club", "2027-07-05")
    text = read_page("/subscriptions")
    assert re.search(r"Rent \$1,098\.50 .*31 Jan 2023 Bills", text)
    assert re.search(r"Tea club \$9\.00 .*5 Jul 2027 Food", text)
    assert text.index("Rent") < text.index("Tea club")
    assert "No subscriptions yet." not in text


def test_no_subscriptions_says_so(read_page):
    assert "No subscriptions yet." in read_page("/subscriptions")


def test_viewing_subscriptions_never_saves_a_month(tracker, read_page, month_is_saved):
    tracker.subscriptions_manager.add_subscription(98, "Bills", "Gym", "2024-01-31")
    assert "Gym" in read_page("/subscriptions")
    assert not month_is_saved() and not month_is_saved("2024", "1")


def test_a_subscription_containing_html_is_shown_as_text(tracker, client, read_page):
    tracker.subscriptions_manager.add_subscription(1, "Food", "<b>bold</b>", "2024-01-01")
    assert "<b>bold</b>" in read_page("/subscriptions")
    assert "<b>" not in client.get("/subscriptions").text
