"""Installing the web app on a phone. How the service worker behaves is checked by hand in Chrome."""

import json
import re
import shutil
import struct

import pytest

import web.phone


def linked(page, kind):
    """The address that a page gives for one kind of link, such as its manifest."""
    [tag] = re.findall(rf'<link rel="{kind}"[^>]*>', page)
    return re.search(r'href="([^"]*)"', tag)[1]


def service_worker(client):
    response = client.get("/service-worker.js")
    assert response.status_code == 200
    return response


def cached_files(client):
    return json.loads(re.search(r"const FILES = (\[.*?\]);", service_worker(client).text, re.S)[1])


@pytest.fixture
def static(tmp_path, monkeypatch):
    """A copy of the static files, which a test can change as an update to the app would."""
    folder = tmp_path / "static"
    shutil.copytree(web.phone.STATIC, folder)
    monkeypatch.setattr(web.phone, "STATIC", folder)
    return folder


def test_the_manifest_describes_the_app(client):
    response = client.get(linked(client.get("/").text, "manifest"))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/manifest+json"
    manifest = response.json()
    assert manifest["name"] == "ExCal"
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == manifest["scope"] == "/"
    assert re.fullmatch("#[0-9a-f]{6}", manifest["theme_color"])


def test_the_icons_are_the_sizes_the_manifest_says(client):
    icons = client.get(linked(client.get("/").text, "manifest")).json()["icons"]
    assert {(icon["sizes"], icon["purpose"]) for icon in icons} == {
        ("192x192", "any"),
        ("512x512", "any"),
        ("512x512", "maskable"),
    }
    for icon in icons:
        response = client.get(icon["src"])
        assert response.status_code == 200
        assert response.headers["content-type"] == icon["type"] == "image/png"
        assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", response.content[16:24])
        assert f"{width}x{height}" == icon["sizes"]


def test_the_service_worker_covers_the_whole_site(client):
    headers = service_worker(client).headers
    assert headers["content-type"].startswith("text/javascript")
    # A worker covers the folder it is served from, so it must be at the top
    page = client.get("/").text
    scripts = re.findall(r'<script[^>]* src="([^"]*)"', page)
    assert any('register("/service-worker.js")' in client.get(script).text for script in scripts)


def test_only_static_files_are_cached(tracker, client):
    tracker.add_expense(5, "Food", "secret")
    files = cached_files(client)
    assert {"/static/offline.html", "/static/style.css", "/static/icon-192.png"} <= set(files)
    assert {"/static/htmx.min.js", "/static/app.js"} <= set(files)
    for file in files:
        assert file.startswith("/static/")
        response = client.get(file)
        assert response.status_code == 200
        assert "secret" not in response.text


def test_every_static_file_is_cached(client, static):
    (static / "vendor").mkdir()
    (static / "vendor" / "new.js").write_text("one")
    assert "/static/vendor/new.js" in cached_files(client)


def test_an_updated_file_changes_the_service_worker(client, static):
    # Browsers install the worker again only if its text has changed
    before = service_worker(client).text
    assert service_worker(client).text == before
    style = static / "style.css"
    style.write_text(style.read_text().replace("1rem", "2rem"))
    after = service_worker(client).text
    assert after != before

    style.rename(static / "renamed.css")
    assert service_worker(client).text not in (before, after)


def test_the_no_connection_page_can_try_again_without_the_server(client, read_page):
    address = "/static/offline.html"
    assert "No connection" in read_page(address)
    page = client.get(address).text
    # An empty address is the page that couldn't be opened
    assert re.search(r'<a [^>]*href=""[^>]*>Try again</a>', page)
    files = [file for file in re.findall(r'(?:src|href)="([^"]*)', page) if file]
    assert files and {file.partition("?")[0] for file in files} <= set(cached_files(client))
