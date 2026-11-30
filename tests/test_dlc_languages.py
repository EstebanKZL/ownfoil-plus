"""Language packs in languages nobody here uses.

Settings > Library > Languages of language packs and commentary: a DLC that is plainly a
language pack, voice-over pack or commentary in a language not chosen stops counting as
missing (complete flag, the card's DLC count, the missing-DLC tile, the game page), and
Files > Language packs you don't use lists the ones already in the library to delete.
Nothing changes while no language is chosen.
"""
import sqlite3

import pytest

import db as db_mod
import dlc_languages
import titledb
from app import create_app
from constants import APP_TYPE_BASE, APP_TYPE_DLC
from db import Apps, Files, Libraries, Titles, db, init_db
from gql import graphql_dispatch

GAME = "0100AAAA00010000"
DLC_STORY = "0100AAAA00011001"     # an ordinary DLC, owned
DLC_GERMAN = "0100AAAA00011002"    # a German language pack, not owned
DLC_SPANISH = "0100AAAA00011003"   # a Spanish language pack, owned


@pytest.mark.parametrize("name, language", [
    ("The Elder Scrolls V: Skyrim German Language Pack", "de"),
    ("EA SPORTS FC™ 26 Latin American Spanish - In-Game Commentary", "es"),
    ("FIFA 21 In-Game Commentary – Portuguese (Brazil)", "pt"),
    ("The Witcher 3: Wild Hunt - Complete Edition Language Pack (DE)", "de"),
    ("Biomutant Chinese Simplified Language DLC", "zh"),
    ("Kingdom Come Deliverance: Royal Edition - Czech Voice-Over Pack", "cs"),
    ("Assassin's Creed The Rebel Collection - Japanese Audio Pack", "ja"),
    ("Bee Simulator Pack de voces - Español", "es"),
    ("Wolfenstein II - Version en langue allemande", "de"),
    ("UK English Language Pack", "en"),
])
def test_a_language_pack_says_its_language(name, language):
    assert dlc_languages.pack_language(name) == language


@pytest.mark.parametrize("name", [
    "International Voice Pack",                    # no language named
    "Premium Adventures and Language Pack",        # a bundle, no language
    "Yoruichi Epilogue - Main Character Voice Pack",
    "Season Pass",
    "French & German Language Pack",               # two languages: not certain
    "The Italian Job Expansion",                   # a language word, but not a pack
    "",
    None,
])
def test_anything_less_certain_is_an_ordinary_dlc(name):
    assert dlc_languages.pack_language(name) is None


def test_nothing_is_hidden_while_no_language_is_chosen():
    assert dlc_languages.hidden("Skyrim German Language Pack", ()) is False
    assert dlc_languages.hidden("Skyrim German Language Pack", ("en", "es")) is True
    assert dlc_languages.hidden("Skyrim Spanish Language Pack", ("en", "es")) is False
    assert dlc_languages.hidden("Season Pass", ("en",)) is False


def test_the_setting_keeps_known_codes_in_order():
    assert dlc_languages.normalize(["ES", "xx", "en", "es", None]) == ["en", "es"]
    assert dlc_languages.normalize(None) == []


@pytest.fixture
def library(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.mkdir()
    monkeypatch.setattr(db_mod, "DB_FILE", str(config / "ownfoil.db"))
    monkeypatch.setattr(db_mod, "TITLES_DB_FILE", str(config / "titles.db"))
    monkeypatch.setattr(titledb.store, "TITLES_DB_FILE", str(config / "titles.db"))
    monkeypatch.setattr(titledb.store, "DB_FILE", str(config / "ownfoil.db"))
    app = create_app(f"sqlite:///{config / 'ownfoil.db'}")
    app.add_url_rule("/api/graphql", view_func=graphql_dispatch, methods=["GET", "POST"])
    init_db(app)
    titledb.store.create_titledb(str(config / "titles.db"))
    with sqlite3.connect(str(config / "titles.db")) as con:
        con.executemany("INSERT INTO titles (id, name) VALUES (?, ?)", [
            (GAME, "A Game"), (DLC_STORY, "A Game - Story Pack"),
            (DLC_GERMAN, "A Game German Language Pack"), (DLC_SPANISH, "A Game Spanish Language Pack")])
    with app.app_context():
        title = Titles(title_id=GAME, have_base=True)
        db.session.add(title)
        lib = Libraries(path=str(tmp_path))
        db.session.add(lib)
        db.session.flush()
        spanish_file = Files(library_id=lib.id, filepath=str(tmp_path / "spanish.nsp"), folder=str(tmp_path), filename="spanish.nsp",
                             extension="nsp", size=1024, identified=True, multicontent=False)
        db.session.add(spanish_file)
        db.session.add_all([
            Apps(title_id=title.id, app_id=GAME, app_version="0", app_type=APP_TYPE_BASE, owned=True),
            Apps(title_id=title.id, app_id=DLC_STORY, app_version="0", app_type=APP_TYPE_DLC, owned=True),
            Apps(title_id=title.id, app_id=DLC_GERMAN, app_version="0", app_type=APP_TYPE_DLC, owned=False),
            Apps(title_id=title.id, app_id=DLC_SPANISH, app_version="0", app_type=APP_TYPE_DLC, owned=True,
                 files=[spanish_file]),
        ])
        db.session.commit()
    return app


def _choose(monkeypatch, *codes):
    monkeypatch.setattr(dlc_languages, "chosen_languages", lambda: tuple(codes))


def _complete(app):
    from library import update_titles
    with app.app_context():
        update_titles()
        db.session.expire_all()   # the flags are written on their own connection
        return Titles.query.filter_by(title_id=GAME).one().complete


def _admin_gql(app, query, monkeypatch):
    import gql.resolvers as resolvers
    monkeypatch.setattr(resolvers, "sees_admin", lambda ctx: True)
    return app.test_client().post("/api/graphql", json={"query": query}).get_json()


def test_with_no_language_chosen_every_dlc_counts(library, monkeypatch):
    _choose(monkeypatch)
    assert _complete(library) is False
    stats = library.test_client().get("/api/graphql", query_string={"query": "{ stats { missingDlc } }"}).get_json()
    assert stats["data"]["stats"]["missingDlc"] == 1


def test_a_pack_in_an_unused_language_is_not_missing(library, monkeypatch):
    _choose(monkeypatch, "en", "es")
    assert _complete(library) is True
    stats = library.test_client().get("/api/graphql", query_string={"query": "{ stats { missingDlc } }"}).get_json()
    assert stats["data"]["stats"]["missingDlc"] == 0


def test_a_pack_in_a_chosen_language_still_counts(library, monkeypatch):
    _choose(monkeypatch, "de")
    assert _complete(library) is False


def test_files_lists_the_owned_packs_in_unused_languages(library, monkeypatch):
    _choose(monkeypatch, "en")
    data = _admin_gql(library, "{ unusedLanguagePacks { appId language files { filename } } }", monkeypatch)
    assert data["data"]["unusedLanguagePacks"] == [
        {"appId": DLC_SPANISH, "language": "es", "files": [{"filename": "spanish.nsp"}]}]
    # Kept on purpose: never listed again.
    with library.app_context():
        Files.query.filter_by(filename="spanish.nsp").one().keep = True
        db.session.commit()
    data = _admin_gql(library, "{ unusedLanguagePacks { appId } }", monkeypatch)
    assert data["data"]["unusedLanguagePacks"] == []


def test_files_lists_nothing_while_no_language_is_chosen(library, monkeypatch):
    _choose(monkeypatch)
    data = _admin_gql(library, "{ unusedLanguagePacks { appId } }", monkeypatch)
    assert data["data"]["unusedLanguagePacks"] == []


def test_the_pages_carry_the_setting_and_the_marks():
    import os
    root = os.path.join(os.path.dirname(__file__), "..", "app")
    read = lambda *p: open(os.path.join(root, *p), encoding="utf-8").read()
    assert 'id="dlcLanguagesInput"' in read("templates", "settings.html")
    assert "dlc_languages:" in read("static", "js", "settings.js")
    game = read("static", "js", "game.js")
    assert "unusedLanguage" in game and "I18N.otherLanguage" in game
    files = read("static", "js", "files.js")
    assert "unusedLanguagePacks" in files and "normalizeLanguageGroup" in files
    from constants import DEFAULT_SETTINGS
    assert DEFAULT_SETTINGS["library"]["management"]["dlc_languages"] == []
