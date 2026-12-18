"""A new install, before the first TitleDB download ends, and the Windows launcher that
running it from Python leaves next to the data."""
import json
import os

import pytest

import fixture

OLD_LAUNCHER = ('@echo off\n'
                'uv tool run --from git+https://github.com/a1ex4/ownfoil ownfoil "%~dp0."\n'
                'pause\n')


@pytest.fixture
def client(shop_app, tmp_path, monkeypatch):
    import app as app_mod
    monkeypatch.setattr(app_mod, "TITLEDB_DIR", str(tmp_path / "titledb"))
    resp = shop_app.client.post("/login", data={"user": "admin", "password": fixture.PASSWORDS["admin"]})
    assert resp.status_code in (302, 303)
    return shop_app.client


def _languages(client):
    html = client.get("/admin/settings").get_data(as_text=True)
    return json.loads(html.split('id="settingsLanguages">', 1)[1].split("</script>", 1)[0])


def test_settings_opens_before_titledb_is_downloaded(client):
    assert client.get("/admin/settings").status_code == 200
    assert _languages(client) == {"US": ["en"]}


@pytest.mark.parametrize("content", ["", '{"US": ["en"', "[]"])
def test_settings_opens_with_a_half_written_language_list(client, tmp_path, content):
    (tmp_path / "titledb").mkdir()
    (tmp_path / "titledb" / "languages.json").write_text(content)
    assert _languages(client) == {"US": ["en"]}


def test_the_chosen_languages_are_offered_without_the_list(client):
    """Or the page would show, and then save, another language than the one set."""
    from settings import settings_transaction
    with settings_transaction() as settings:
        settings["titles"].update(region="ES", language="es")
        settings["library"]["management"]["organizer"].update(name_region="GB", name_language="en")
    assert _languages(client) == {"ES": ["es"], "GB": ["en"], "US": ["en"]}


def test_titles_can_be_saved_before_titledb_is_downloaded(client):
    resp = client.post("/api/settings/titles", json={"region": "US", "language": "en"})
    assert resp.status_code == 200 and resp.get_json()["success"] is True
    resp = client.post("/api/settings/titles", json={"region": "XX", "language": "xx"})
    assert resp.get_json()["success"] is False


def test_the_downloaded_list_is_used_as_it_is(client, tmp_path):
    (tmp_path / "titledb").mkdir()
    (tmp_path / "titledb" / "languages.json").write_text('{"US": ["en", "es"], "ES": ["es"]}')
    assert _languages(client) == {"ES": ["es"], "US": ["en", "es"]}


@pytest.fixture
def launcher(tmp_path, monkeypatch):
    from ownfoil import cli
    real = os.name

    def write():
        # Only while it runs: pathlib and pytest read os.name too.
        cli.os.name = "nt"
        try:
            cli._write_windows_launcher(str(tmp_path))
        finally:
            cli.os.name = real
        return (tmp_path / "ownfoil.bat").read_bytes().decode()
    return write


def test_the_windows_launcher_runs_this_project(launcher):
    text = launcher()
    assert "git+https://github.com/EstebanKZL/ownfoil-plus ownfoil" in text
    assert "a1ex4" not in text


def test_a_launcher_written_by_an_older_version_is_corrected(launcher, tmp_path):
    (tmp_path / "ownfoil.bat").write_bytes(OLD_LAUNCHER.replace("\n", "\r\n").encode())
    assert "EstebanKZL/ownfoil-plus" in launcher()


def test_a_launcher_the_user_changed_is_left_alone(launcher, tmp_path):
    mine = OLD_LAUNCHER.replace("pause", "rem mine").replace("\n", "\r\n")
    (tmp_path / "ownfoil.bat").write_bytes(mine.encode())
    assert launcher() == mine
