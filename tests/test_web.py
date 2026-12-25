"""What every page of the web app has in common, and starting the server."""

import logging
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import config
import store
from errors import ExCalError

SRC = Path(__file__).parent.parent / "src"


# ── who can use it ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "host",
    ["localhost", "LOCALHOST:8000", "127.0.0.1", "127.0.0.1:9000", "box.tail1234.ts.net", "a.b.ts.net:443"],
)
def test_allowed_hosts(client, host):
    assert client.get("/", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "evil.example",
        "evil.example:8000",
        "localhost.evil.example",
        "evilts.net",
        ".ts.net",
        "box.ts.net.evil.example",
        "evil.example/.ts.net",
        "127.0.0.1:x",
        "192.168.1.5",
        "",
    ],
)
@pytest.mark.parametrize("address", ["/", "/static/style.css"])
def test_other_hosts_are_refused(tracker, client, host, address):
    tracker.add_expense(5, "Food", "secret")
    response = client.get(address, headers={"Host": host})
    assert response.status_code == 400
    assert "opened from this address" in response.text
    assert "secret" not in response.text


def test_a_second_host_is_refused(client):
    headers = [("Host", "localhost"), ("Host", "evil.example")]
    assert client.get("/", headers=headers).status_code == 400


CHANGES = ["POST", "PUT", "PATCH", "DELETE"]


@pytest.mark.parametrize("method", CHANGES)
@pytest.mark.parametrize(
    "host, origin",
    [
        ("localhost:8000", "http://localhost:8000"),
        ("LOCALHOST", "http://localhost"),
        # HTTPS ends at Tailscale, so the server can't know the scheme
        ("box.tail1234.ts.net", "https://box.tail1234.ts.net"),
    ],
)
def test_changes_from_the_apps_own_pages_are_let_through(client, method, host, origin):
    headers = {"Host": host, "Origin": origin}
    assert client.request(method, "/nowhere", headers=headers).status_code == 404


@pytest.mark.parametrize("method", CHANGES)
@pytest.mark.parametrize(
    "origin",
    [
        None,
        "null",
        "",
        "http://evil.example",
        "http://localhost",
        "http://localhost:9000",
        "http://127.0.0.1:8000",
        "http://localhost:8000.evil.example",
        "http://evil.example/localhost:8000",
        "http://evil.example@localhost:8000",
        "localhost:8000",
    ],
)
def test_changes_from_elsewhere_are_refused(client, method, origin):
    del client.headers["Origin"]
    headers = {"Host": "localhost:8000"} | ({} if origin is None else {"Origin": origin})
    response = client.request(method, "/expenses", headers=headers)
    assert response.status_code == 403
    assert "only accepts changes from its own pages" in response.text


def test_a_second_origin_is_refused(client):
    del client.headers["Origin"]
    headers = [("Origin", "http://localhost"), ("Origin", "http://evil.example")]
    assert client.post("/expenses", headers=headers).status_code == 403


def test_viewing_needs_no_origin(client):
    del client.headers["Origin"]
    assert client.get("/").status_code == 200
    assert client.get("/", headers={"Origin": "null"}).status_code == 200


# ── headers and files ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("address", ["/", "/subscriptions", "/piggybank", "/month/2024-13", "/nowhere"])
def test_pages_are_never_stored_or_framed(client, address):
    check_page_headers(client.get(address).headers)


def check_page_headers(headers):
    assert headers["cache-control"] == "no-store"
    assert headers["x-frame-options"] == "DENY"
    policy = headers["content-security-policy"]
    assert "frame-ancestors 'none'" in policy and "default-src 'self'" in policy


def test_pages_load_everything_from_the_app(tracker, client):
    tracker.add_expense(5, "Food", "lunch")
    page = client.get("/").text
    addresses = re.findall(r"""(?:src|href|action)=["']([^"']*)""", page)
    assert addresses and all(re.match(r"/(?!/)", address) for address in addresses)
    files = [address for address in addresses if address.startswith("/static/")]
    assert files
    for file in files:
        response = client.get(file)
        assert response.status_code == 200
        # The name that marks a file as SVG looks like an address, but is never loaded
        text = response.text.replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"""(https?:|["'`(])//""", text)


def test_there_are_no_generated_api_pages(client):
    for address in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(address).status_code == 404


# ── when something is wrong ───────────────────────────────────────────────────


def test_an_unknown_address_gets_a_readable_page(read_page):
    assert "There is no page at this address" in read_page("/nowhere", status=404)


def test_a_broken_config_gets_a_readable_page(read_page, tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("database = ''")
    assert f"database must be set to a file path in {path}" in read_page("/", status=500)


def test_an_unusable_database_gets_a_readable_page(read_page, database):
    database.write_text("Dear diary, this is not a database.\n" * 100)
    assert f"Could not use the database {database}: file is not a database" in (
        read_page("/", status=500)
    )


def test_a_failed_upgrade_gets_a_readable_page(read_page, version_1_database, monkeypatch):
    monkeypatch.setattr(store, "STEPS", (store.STEPS[0], ("INSERT INTO nowhere VALUES (1)",)))
    assert f"Could not upgrade the database {version_1_database}, so it was left as it was" in (
        read_page("/", status=500)
    )


def test_a_busy_database_gets_a_readable_page(tracker, read_page, database, monkeypatch):
    tracker.store.close()
    monkeypatch.setattr(store, "BUSY_TIMEOUT", 0.05)
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("PRAGMA locking_mode = EXCLUSIVE")
        other.execute("BEGIN EXCLUSIVE")
        assert f"The database {database} is busy" in read_page("/", status=503)
    read_page("/")


@pytest.fixture
def broken_expense(tracker, database):
    """Someone has put a date that can't be read into the database by hand."""
    tracker.add_expense(5, "Food", "lunch")
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("UPDATE expenses SET date = 'soonish'")
        connection.commit()


def test_an_unexpected_error_gets_a_readable_page(broken_expense, client):
    # As a browser sees it. By default, the test client raises the error instead
    browser = TestClient(client.app, base_url="http://localhost", raise_server_exceptions=False)
    response = browser.get("/")
    assert response.status_code == 500
    assert "Something went wrong" in response.text and "log" in response.text
    for detail in ("soonish", "ValueError", "Traceback"):
        assert detail not in response.text
    check_page_headers(response.headers)


def test_an_unexpected_error_during_a_change_is_shown_beside_the_form(
    fixed_now, broken_expense, client
):
    headers = {"Origin": "http://localhost", "HX-Request": "true"}
    browser = TestClient(client.app, base_url="http://localhost", raise_server_exceptions=False)
    form = {"token": "t" * 20, "amount": "5", "category": "Food", "date": "2024-03-04"}
    response = browser.post("/expenses?month=2024-03", data=form, headers=headers)
    assert response.status_code == 500
    assert "unexpected problem" in response.text and "<html" not in response.text
    assert response.headers["hx-retarget"] == "find .messages"
    assert response.headers["x-excal"] == "1"  # Without it, app.js would say that ExCal didn't answer
    check_page_headers(response.headers)


def test_an_unexpected_error_still_reaches_the_server_to_be_logged(broken_expense, client):
    with pytest.raises(ValueError, match="soonish"):
        client.get("/")


# ── starting the server ───────────────────────────────────────────────────────


@pytest.fixture
def start(make_tracker, tmp_path, monkeypatch):
    """Start the server, without waiting for requests, and return where it would listen."""
    import uvicorn

    import serve

    started = []
    monkeypatch.setattr(config, "app_folder", lambda: tmp_path)
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: started.append(options))

    def run():
        serve.main()
        [options] = started
        return options["host"], options["port"]

    return run


def test_the_server_listens_on_this_computer_only(start):
    assert start() == ("127.0.0.1", 8000)


def test_the_port_comes_from_the_config(start, tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("port = 9000\nhost = '0.0.0.0'\n" + path.read_text())
    assert start() == ("127.0.0.1", 9000)


def test_creating_the_database_is_logged_at_startup(start, database, caplog):
    caplog.set_level(logging.INFO)
    start()
    assert database.exists()
    assert f"Creating database {database}" in caplog.messages


def test_upgrading_the_database_is_logged_at_startup(start, version_1_database, fixed_now, caplog):
    caplog.set_level(logging.INFO)
    start()
    copy = version_1_database.with_name("excal-v1-2024-03-15.db")
    assert copy.exists()
    assert (
        f"Upgraded the database {version_1_database}. A copy from before the upgrade is at {copy}"
    ) in caplog.messages


@pytest.mark.parametrize("text", ["database = ''", "database = 'config.toml/x.db'"])
def test_the_server_does_not_start_if_it_cannot_work(start, tmp_path, text):
    (tmp_path / "config.toml").write_text(text)
    with pytest.raises(ExCalError):
        start()


def test_the_cli_never_imports_the_web_app(tmp_path):
    (tmp_path / "config.toml").write_text("database = 'excal.db'\n[categories]\nneeds = ['Food']\n")
    script = f"""
import sys
from pathlib import Path
sys.path.insert(0, {str(SRC)!r})
import config, main
config.app_folder = lambda: Path({str(tmp_path)!r})
for command in (["add", "5", "Food", "x"], ["view"], ["summary"], ["subscriptions"], ["piggybank"]):
    main.main(command)
web = {{"web", "serve", "fastapi", "starlette", "pydantic", "jinja2", "uvicorn"}}
print("Imported:", sorted(web & {{name.partition(".")[0] for name in sys.modules}}))
"""
    run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    assert run.stdout.endswith("Imported: []\n")
