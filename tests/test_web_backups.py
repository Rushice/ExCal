"""The warning on every page when backups have stopped reaching the owner's PC."""

import pytest

pytestmark = pytest.mark.usefixtures("fixed_now")  # Midnight UTC at the start of 2024-03-15

PAGES = [("/", 200), ("/month/2024-01", 200), ("/month/2024-13", 400), ("/nowhere", 404)]


@pytest.fixture
def record_fetch(make_tracker, tmp_path):
    """Turn backups on, and record the time of the PC's last fetch if given."""

    def record(text=None):
        config = tmp_path / "config.toml"
        config.write_text("backups = 'copies'\n" + config.read_text())
        (tmp_path / "copies").mkdir()
        if text is not None:
            (tmp_path / "copies" / "last-fetch").write_text(text)

    return record


@pytest.mark.parametrize("address, status", PAGES)
def test_no_warning_without_backups_in_the_config(read_page, address, status):
    assert "backup" not in read_page(address, status)


@pytest.mark.parametrize("address, status", PAGES)
def test_no_warning_after_a_recent_fetch(record_fetch, read_page, address, status):
    record_fetch("2024-03-14T12:00:00Z\n")
    assert "backup" not in read_page(address, status)


@pytest.mark.parametrize("address, status", PAGES)
def test_an_old_fetch_is_warned_about(record_fetch, read_page, address, status):
    record_fetch("2024-03-10T12:00:00Z\n")
    text = read_page(address, status)
    assert "Warning: Your PC last fetched a recent backup on 2024-03-10" in text


@pytest.mark.parametrize("address, status", PAGES)
def test_a_missing_fetch_is_warned_about(record_fetch, read_page, address, status):
    record_fetch()
    assert "Warning: Your PC has no recorded backup" in read_page(address, status)


def test_a_missing_backups_folder_is_warned_about(record_fetch, read_page, tmp_path):
    record_fetch()
    (tmp_path / "copies").rmdir()
    assert "Your PC has no recorded backup" in read_page("/")


@pytest.mark.parametrize(
    "time, warned", [("2024-03-12T00:00:00Z", False), ("2024-03-11T23:59:59Z", True)]
)
def test_the_warning_starts_after_3_days(record_fetch, read_page, time, warned):
    record_fetch(time)
    assert ("Your PC last fetched" in read_page("/")) == warned


# A time from a wrong clock would otherwise hide the warning until that day
@pytest.mark.parametrize("text", ["", "soon", "2024-03-14T12:00:00", "2031-01-01T00:00:00Z"])
def test_an_unusable_time_counts_as_missing(record_fetch, read_page, text):
    record_fetch(text)
    assert "Your PC has no recorded backup" in read_page("/")


def test_other_hosts_are_told_nothing_about_backups(record_fetch, client):
    record_fetch()
    response = client.get("/", headers={"Host": "evil.example"})
    assert response.status_code == 400
    assert "backup" not in response.text
