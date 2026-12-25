"""The web app's subscriptions page."""

import re

import pytest

from conftest import read_form, visible_text

pytestmark = pytest.mark.usefixtures("fixed_now")

ADD = "add-subscription"
GYM = {"amount": "98", "category": "Bills", "description": "Gym", "date": "2024-01-31"}


@pytest.fixture
def subscribe(make_tracker):
    """Add a subscription from outside the web app."""

    def add(description="Gym", amount=98, category="Bills"):
        manager = make_tracker().subscriptions_manager
        manager.add_subscription(amount, category, description, "2024-01-31")

    return add


@pytest.fixture
def saved(make_tracker):
    """The subscriptions that a fresh run finds."""

    def read():
        return [
            (s.id, s.amount, s.category, s.description, s.date)
            for s in make_tracker().subscriptions_manager.subscriptions
        ]

    return read


@pytest.fixture
def page(client):
    """The page's HTML now."""
    return lambda: client.get("/subscriptions").text


# ── viewing ───────────────────────────────────────────────────────────────────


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


# ── adding ────────────────────────────────────────────────────────────────────


def test_adding_a_subscription_saves_it_and_shows_the_new_list(page, submit, saved):
    before = page()
    response = submit(before, ADD, **GYM)
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Added subscription Gym: $98.00 in Bills, starting 2024-01-31" in text
    assert "From 31 Jan 2024" in text
    assert saved() == [(1, 98, "Bills", "Gym", "2024-01-31")]
    # The form that comes back is empty, for another one
    old, new = read_form(before, ADD)[2], read_form(response.text, ADD)[2]
    assert new.pop("token") != old.pop("token")
    assert new == old and not any(new.values())


def test_the_page_says_that_saved_months_do_not_change(read_page):
    assert "Months already saved don't change" in read_page("/subscriptions")


def test_changing_subscriptions_leaves_saved_months_alone(tracker, subscribe, page, submit, make_tracker):
    subscribe()
    tracker.add_expense(5, "Food", "Tea")
    submit(page(), "edit-subscription-1", amount="120")
    submit(page(), ADD, **GYM | {"description": "Pool"})
    submit(page(), "delete-subscription-1")
    rows = make_tracker().view_month("2024-03").expenses.rows
    assert [(e.description, e.amount) for e in rows] == [("Gym", 98), ("Tea", 5)]


REFUSED = [
    ({"amount": "abc"}, "Invalid amount 'abc'. Use a number, such as 12.50"),
    ({"amount": "-3"}, "Amount must be at least 0.01"),
    ({"date": ""}, "Invalid date ''"),
    ({"date": "2024-02-30"}, "Invalid date '2024-02-30'"),
    ({"category": "Fod"}, "Did you mean Food?"),
]


@pytest.mark.parametrize("typed, message", REFUSED)
def test_a_refused_subscription_keeps_what_was_typed(page, submit, saved, typed, message):
    html = page()
    typed = GYM | {"description": '<b>"Mom\'s"</b>'} | typed
    response = submit(html, ADD, **typed)
    assert response.status_code == 422
    assert message in visible_text(response.text)
    assert "<b>" not in response.text
    fields = read_form(response.text, ADD)[2]
    for name in ("amount", "description", "date"):
        assert fields[name] == typed[name]
    assert saved() == []
    # It is the same form, so once corrected it still saves once
    assert fields["token"] == read_form(html, ADD)[2]["token"]
    assert submit(response.text, ADD, **GYM).status_code == 200


def test_sending_a_form_again_saves_once_and_shows_what_was_saved(page, submit, saved):
    html = page()
    submit(html, ADD, **GYM)
    for changes in ({"description": "Banquet"}, {"amount": "abc"}):
        response = submit(html, ADD, **GYM | changes)
        assert response.status_code == 200
        text = visible_text(response.text)
        assert "This form was already saved" in text and "Gym" in text
        assert "Banquet" not in response.text and "abc" not in response.text
    assert len(saved()) == 1


def test_two_forms_add_two_identical_subscriptions(page, submit, saved):
    submit(page(), ADD, **GYM)
    submit(page(), ADD, **GYM)
    assert [row[0] for row in saved()] == [1, 2]


def test_a_form_can_be_sent_again_after_a_failed_save(
    tracker, page, submit, saved, break_saves, repair_saves
):
    html = page()
    break_saves("subscriptions")
    response = submit(html, ADD, **GYM)
    assert response.status_code == 500 and "disk full" in response.text
    assert read_form(response.text, ADD)[2]["description"] == "Gym"
    repair_saves()
    assert "✓ Added" in submit(html, ADD, **GYM).text
    assert len(saved()) == 1


@pytest.mark.parametrize("token", [None, "", "short"])
def test_a_form_without_a_usable_token_saves_nothing(page, submit, saved, token):
    assert submit(page(), ADD, **GYM, token=token).status_code == 400
    assert saved() == []


# ── editing ───────────────────────────────────────────────────────────────────


def test_editing_a_subscription_replaces_its_details_and_keeps_its_id(subscribe, page, submit, saved):
    subscribe()
    subscribe("Rent", 1000)
    html = page()
    # The form starts with what is saved
    assert read_form(html, "edit-subscription-1")[2] == GYM | {"amount": "98.00"}
    new = {"amount": "9.5", "category": "Food", "description": "Tea club", "date": "2024-02-01"}
    response = submit(html, "edit-subscription-1", **new)
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Updated subscription Tea club: $9.50 in Food, starting 2024-02-01" in text
    assert "Rent" in text and "Gym" not in text
    assert saved() == [
        (1, 9.5, "Food", "Tea club", "2024-02-01"),
        (2, 1000, "Bills", "Rent", "2024-01-31"),
    ]


@pytest.mark.parametrize("typed, message", REFUSED)
def test_a_refused_edit_keeps_what_was_typed(subscribe, page, submit, saved, typed, message):
    subscribe()
    before = saved()
    typed = GYM | {"amount": "5", "description": '<b>"Mom\'s"</b>'} | typed
    response = submit(page(), "edit-subscription-1", **typed)
    assert response.status_code == 422
    assert message in visible_text(response.text)
    assert "<b>" not in response.text
    fields = read_form(response.text, "edit-subscription-1")[2]
    for name in ("amount", "description", "date"):
        assert fields[name] == typed[name]
    assert saved() == before


def test_a_category_that_left_the_config_has_to_be_replaced(subscribe, page, submit, saved, tmp_path):
    subscribe()
    path = tmp_path / "config.toml"
    # Similar enough that ExCal would take the old name to mean the new one
    path.write_text(path.read_text().replace("'Bills'", "'Bills and rent'"))
    html = page()
    assert "Bills is no longer in your config. Choose another category to save changes" in visible_text(html)
    assert "category" not in read_form(html, "edit-subscription-1")[2]
    response = submit(html, "edit-subscription-1", amount="5")
    assert response.status_code == 422 and "Category" in visible_text(response.text)
    assert saved() == [(1, 98, "Bills", "Gym", "2024-01-31")]
    response = submit(html, "edit-subscription-1", category="Food")
    assert "no longer in your config" not in response.text
    assert saved() == [(1, 98, "Food", "Gym", "2024-01-31")]


# ── deleting ──────────────────────────────────────────────────────────────────


def test_deleting_a_subscription(subscribe, page, submit, saved):
    subscribe()
    subscribe("Rent", 1000)
    html = page()
    assert 'hx-confirm="Delete Gym?' in html
    response = submit(html, "delete-subscription-1")
    assert response.status_code == 200
    text = visible_text(response.text)
    assert "✓ Deleted subscription Gym: $98.00" in text and "Rent" in text
    assert "edit-subscription-1" not in response.text
    assert [row[0] for row in saved()] == [2]


# ── every change to one that exists ───────────────────────────────────────────


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_an_out_of_date_page_changes_nothing_else(subscribe, page, submit, saved, action):
    subscribe()
    html = page()
    submit(html, "delete-subscription-1")
    subscribe("Rent")
    response = submit(html, f"{action}-subscription-1")
    assert response.status_code == 404
    assert "Subscription with ID 1 does not exist." in visible_text(response.text)
    assert [row[:4] for row in saved()] == [(2, 98, "Bills", "Rent")]


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_a_failed_change_shows_why(subscribe, page, submit, saved, break_saves, action):
    subscribe()
    html = page()
    break_saves("subscriptions")
    response = submit(html, f"{action}-subscription-1", **{"amount": "5"} if action == "edit" else {})
    assert response.status_code == 500 and "disk full" in response.text
    assert saved() == [(1, 98, "Bills", "Gym", "2024-01-31")]


@pytest.mark.parametrize("form", [ADD, "edit-subscription-1", "delete-subscription-1"])
def test_changes_from_another_site_save_nothing(subscribe, client, page, submit, saved, form):
    subscribe()
    html = page()
    client.headers["Origin"] = "http://evil.example"
    typed = {} if form.startswith("delete") else GYM | {"amount": "5"}
    assert submit(html, form, **typed).status_code == 403
    assert saved() == [(1, 98, "Bills", "Gym", "2024-01-31")]
