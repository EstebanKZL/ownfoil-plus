"""The Library's File check filter, several folders at once, and a file's full path.

- titles/apps(fileChecks:) keep the games with a file in any chosen group: VALID,
  MODIFIED (modified or repack), DAMAGED (corrupt or signature failed), UNCHECKED. The
  groups are the verification statuses, so every verdict lands in exactly one.
- titles/apps(libraryIds:) keep the games with a file in any of the chosen folders.
- The game page copies a file's full path for whoever sees the files.
"""
import itertools
import json
import os
import types

import pytest

import db as db_mod
import titledb
from app import create_app
from constants import APP_TYPE_BASE
from containers.verification import (STATUS_CORRUPT, STATUS_MODIFIED, STATUS_REPACK,
                                     STATUS_SIGNATURE_FAILED, STATUS_SIGNATURE_OK,
                                     STATUS_UNVERIFIED, STATUS_VALID, status_of)
from db import Apps, Files, Libraries, Titles, db, init_db
from gql import graphql_dispatch
from gql.resolvers import FILE_CHECK_CONDITIONS

ROOT = os.path.join(os.path.dirname(__file__), "..", "app")

GROUP_OF = {
    STATUS_VALID: 'VALID', STATUS_SIGNATURE_OK: 'VALID',
    STATUS_MODIFIED: 'MODIFIED', STATUS_REPACK: 'MODIFIED',
    STATUS_CORRUPT: 'DAMAGED', STATUS_SIGNATURE_FAILED: 'DAMAGED',
    STATUS_UNVERIFIED: 'UNCHECKED',
}

# Every combination of the three verdict columns, each one game in folder A or B.
VERDICTS = list(itertools.product((None, True, False), repeat=3))


def _title_id(n):
    return f"01000000{n:04X}0000"


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def library(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.mkdir()
    titledb_dir = tmp_path / "titledb"
    titledb_dir.mkdir()
    monkeypatch.setattr(db_mod, "DB_FILE", str(config / "ownfoil.db"))
    monkeypatch.setattr(db_mod, "TITLES_DB_FILE", str(config / "titles.db"))
    monkeypatch.setattr(titledb.store, "TITLES_DB_FILE", str(config / "titles.db"))
    monkeypatch.setattr(titledb.store, "DB_FILE", str(config / "ownfoil.db"))

    app = create_app(f"sqlite:///{config / 'ownfoil.db'}")
    app.add_url_rule("/api/graphql", view_func=graphql_dispatch, methods=["GET", "POST"])
    init_db(app)

    names = {_title_id(i): {"id": _title_id(i), "name": f"Game {i}"} for i in range(len(VERDICTS))}
    region_file = titledb_dir / "titles.US.en.json"
    region_file.write_text(json.dumps(names))
    (titledb_dir / "cnmts.json").write_text("{}")
    (titledb_dir / "versions.json").write_text("{}")

    expected = {}
    folders = {}
    with app.app_context():
        titledb.store.import_from_json(str(region_file), "US.en")
        for name in ("A", "B", "C"):
            row = Libraries(path=str(tmp_path / name))
            db.session.add(row)
            db.session.flush()
            folders[name] = row.id
        for i, (sig, hsh, mod) in enumerate(VERDICTS):
            title_id = _title_id(i)
            title = Titles(title_id=title_id, have_base=True)
            db.session.add(title)
            db.session.flush()
            base = Apps(title_id=title.id, app_id=title_id, app_version="0",
                        app_type=APP_TYPE_BASE, owned=True)
            db.session.add(base)
            db.session.flush()
            folder = "A" if i % 2 == 0 else "B"
            f = Files(library_id=folders[folder], filepath=str(tmp_path / folder / f"{title_id}.nsp"),
                      filename=f"{title_id}.nsp", extension="nsp", size=1000, identified=True,
                      signature_valid=sig, hash_valid=hsh, hash_modified=mod)
            db.session.add(f)
            db.session.flush()
            base.files.append(f)
            expected[title_id] = (GROUP_OF[status_of(sig, hsh, mod)], folder)
        db.session.commit()

    return types.SimpleNamespace(app=app, client=app.test_client(), expected=expected,
                                 folders=folders)


QUERY = """
    query($checks: [String!], $folders: [Int!], $folder: Int) {
        titles(owned: true, fileChecks: $checks, libraryIds: $folders, libraryId: $folder,
               page: 1, pageSize: 100) { total items { titleId } }
        apps(owned: true, appType: [BASE], fileChecks: $checks, libraryIds: $folders,
             libraryId: $folder, page: 1, pageSize: 100) { total items { appId } }
    }"""


def _ask(library, **variables):
    resp = library.client.post("/api/graphql", json={"query": QUERY, "variables": variables})
    body = resp.get_json()
    assert "errors" not in body, body.get("errors")
    titles = {t["titleId"] for t in body["data"]["titles"]["items"]}
    apps = {a["appId"] for a in body["data"]["apps"]["items"]}
    assert titles == apps          # both queries of the Library answer the same
    return titles


def test_the_groups_cover_every_verification_status():
    assert set(GROUP_OF.values()) == set(FILE_CHECK_CONDITIONS)


@pytest.mark.parametrize("group", sorted(FILE_CHECK_CONDITIONS))
def test_each_group_holds_exactly_its_statuses(library, group):
    wanted = {t for t, (g, _) in library.expected.items() if g == group}
    assert wanted, group           # the fixture has every group
    assert _ask(library, checks=[group]) == wanted


def test_every_game_lands_in_exactly_one_group(library):
    seen = [_ask(library, checks=[g]) for g in FILE_CHECK_CONDITIONS]
    assert sum(len(s) for s in seen) == len(library.expected)
    assert set().union(*seen) == set(library.expected)


def test_several_groups_are_any_of_them(library):
    wanted = {t for t, (g, _) in library.expected.items() if g in ("MODIFIED", "DAMAGED")}
    assert _ask(library, checks=["modified", "DAMAGED"]) == wanted


def test_unknown_or_no_groups_filter_nothing(library):
    everything = set(library.expected)
    assert _ask(library) == everything
    assert _ask(library, checks=[]) == everything
    assert _ask(library, checks=["NOPE"]) == everything


def test_folders_one_or_several(library):
    in_a = {t for t, (_, f) in library.expected.items() if f == "A"}
    a, b, c = (library.folders[n] for n in "ABC")
    assert _ask(library, folder=a) == in_a                     # the old one-folder way
    assert _ask(library, folders=[a]) == in_a
    assert _ask(library, folders=[a, b]) == set(library.expected)
    assert _ask(library, folders=[c]) == set()                 # an empty folder
    assert _ask(library, folder=a, folders=[b]) == set(library.expected)


def test_folders_and_checks_together(library):
    a = library.folders["A"]
    wanted = {t for t, (g, f) in library.expected.items() if f == "A" and g == "VALID"}
    assert _ask(library, folders=[a], checks=["VALID"]) == wanted


def test_the_file_check_is_for_staff_only(shop_app):
    """A shop user may not see the files' verdicts: the filter is left out for them."""
    import fixture
    client = shop_app.client
    client.post("/login", data={"user": "shopper", "password": fixture.PASSWORDS["shopper"]})
    query = """{ a: titles(owned: true, page: 1, pageSize: 5) { total }
                 b: titles(owned: true, fileChecks: ["DAMAGED"], page: 1, pageSize: 5) { total } }"""
    data = client.post("/api/graphql", json={"query": query}).get_json()
    assert "errors" not in data, data
    assert data["data"]["a"]["total"] == data["data"]["b"]["total"]


# --- the Library page ------------------------------------------------------------------

def test_the_library_page_sends_both_filters():
    js = _read("static", "js", "library.js")
    assert "$libraryIds: [Int!]" in js and "libraryIds: $libraryIds" in js
    assert "$fileChecks: [String!]" in js and "fileChecks: $fileChecks" in js
    assert "$libraryId: Int" not in js and "activeFolder " not in js
    page = _read("templates", "index.html")
    assert 'class="btn-check folder-toggle" type="checkbox"' in page or 'type="checkbox" class="btn-check folder-toggle"' in page
    assert "file-check-toggle" in page


def test_the_file_check_filter_is_shown_to_staff_with_the_marks_on(shop_app):
    import fixture
    client = shop_app.client
    client.post("/login", data={"user": "admin", "password": fixture.PASSWORDS["admin"]})
    page = client.get("/").get_data(as_text=True)
    assert 'id="fileCheckValid"' in page and 'id="fileCheckDamaged"' in page
    client.get("/logout")
    client.post("/login", data={"user": "shopper", "password": fixture.PASSWORDS["shopper"]})
    page = client.get("/").get_data(as_text=True)
    assert 'id="fileCheckValid"' not in page


# --- the game page ------------------------------------------------------------------------

def test_the_game_page_copies_a_files_full_path():
    js = _read("static", "js", "game.js")
    assert "copyPathButton(" in js and "f.filepath" in js
    page = _read("templates", "game.html")
    assert "copyPath:" in page and "pathCopied:" in page
