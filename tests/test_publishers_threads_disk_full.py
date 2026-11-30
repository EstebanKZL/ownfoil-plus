"""Several publishers at once, compression threads, and a disk that fills up.

- The Library's publisher filter takes several publishers; its search box narrows the
  list and can choose every one it finds.
- A solid compression on automatic threads shares the machine's threads among the
  compressions running at once: one game alone used to get 3.
- A write that runs out of disk room fails saying so (which disk, how much is free),
  and Combine/Split refuse before writing when the room isn't there.
"""
import os
from collections import namedtuple

import pytest

import utils
from containers import compression, merge

ROOT = os.path.join(os.path.dirname(__file__), "..", "app")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


# --- publishers ---------------------------------------------------------------------------

def test_the_library_filter_chooses_several_publishers():
    page = _read("templates", "index.html")
    assert 'id="publisherSearch"' in page and 'id="publisherPickFound"' in page
    assert 'class="form-check-input publisher-toggle"' in page
    assert 'id="publisherFilter"' not in page and "<datalist" not in page
    js = _read("static", "js", "library.js")
    assert "$publishers: [String!]" in js and "publishers: $publishers" in js
    assert "$publisher: String" not in js and "activePublisher " not in js
    # A game page's ?publisher= link still lands on that one publisher.
    assert "get('publisher')" in js and "setChosenPublishers(" in js


def test_graphql_takes_several_publishers(shop_app):
    import fixture
    client = shop_app.client
    client.post("/login", data={"user": "admin", "password": fixture.PASSWORDS["admin"]})
    query = """{ titles(owned: true, publishers: ["Nobody Inc", "Nobody Ltd"], page: 1, pageSize: 5) { total }
                 apps(publishers: ["Nobody Inc"], page: 1, pageSize: 5) { total } }"""
    data = client.post("/api/graphql", json={"query": query}).get_json()
    assert "errors" not in data, data
    assert data["data"]["titles"]["total"] == 0 and data["data"]["apps"]["total"] == 0


# --- compression threads --------------------------------------------------------------------

def test_one_compression_alone_gets_every_thread(monkeypatch):
    monkeypatch.setattr(compression, "cpu_count", lambda: 16)
    assert compression.solid_threads({"threads": 0}, running=1) == 16
    assert compression.solid_threads({"threads": 0}, running=4) == 4
    assert compression.solid_threads({"threads": 0}, running=12) == 3     # never fewer than 3
    assert compression.solid_threads({"threads": 6}, running=1) == 6      # set in Settings: that


def test_the_task_counts_the_compressions_running():
    source = _read("tasks.py")
    assert "task_name='compress_file', status='running'" in source and "running=running" in source


# --- a disk that fills up ---------------------------------------------------------------------

class _WinFull(OSError):
    winerror = 112


def test_a_full_disk_is_recognised():
    assert utils.is_disk_full(OSError(28, "No space left on device"))
    assert utils.is_disk_full(_WinFull(None, "There is not enough space on the disk"))
    try:
        try:
            raise OSError(28, "No space left on device")
        except OSError as inner:
            raise RuntimeError("compression failed") from inner
    except RuntimeError as wrapped:
        assert utils.is_disk_full(wrapped)
    assert not utils.is_disk_full(OSError(2, "No such file"))
    assert not utils.is_disk_full(ValueError("x"))


def test_the_error_says_which_disk_and_how_much_is_free(tmp_path):
    err = utils.disk_full_error(tmp_path / "Game [0100AAAA00010000].nsz", needed=5 * 1024 ** 3)
    assert isinstance(err, utils.DiskFullError) and err.errno == 28
    text = str(err)
    assert "Not enough free space" in text and "Game [0100AAAA00010000].nsz" in text
    assert "free" in text and "5.0 GB needed" in text


def test_combine_and_split_refuse_before_writing_without_room(tmp_path, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(merge.shutil, "disk_usage", lambda p: usage(10, 10, 1024))
    with pytest.raises(utils.DiskFullError):
        merge._ensure_room(tmp_path / "out.nsp", 10 * 1024 ** 2)
    assert not (tmp_path / "out.nsp").exists()
    monkeypatch.setattr(merge.shutil, "disk_usage", lambda p: usage(10, 10, 10 * 1024 ** 3))
    merge._ensure_room(tmp_path / "out.nsp", 10 * 1024 ** 2)      # enough: no error


def test_a_failed_compression_leaves_no_partial_file(tmp_path, monkeypatch):
    source = tmp_path / "Game.nsp"
    source.write_bytes(b"x")
    partial = tmp_path / "Game.nsz"
    monkeypatch.setattr(compression, "_ensure_keys", lambda: None)

    def fills_the_disk(*args, **kwargs):
        partial.write_bytes(b"half")
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(compression.nsz, "solidCompress", fills_the_disk)
    monkeypatch.setattr(compression, "_use_block", lambda ext, opts: False)
    with pytest.raises(OSError):
        compression.compress_to(source, tmp_path, {"threads": 0})
    assert not partial.exists()


def test_the_tasks_turn_a_full_disk_into_the_plain_error():
    source = _read("tasks.py")
    assert source.count("raise disk_full_error(") == 3     # compress/decompress, combine, split
