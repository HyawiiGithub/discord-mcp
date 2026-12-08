import json
import tempfile
from pathlib import Path

from cursor import CursorStore


def test_get_set_reset(tmp_path):
    p = tmp_path / "cursor.json"
    store = CursorStore(str(p))
    assert store.get("123") is None
    store.set("123", "msg-1")
    assert store.get("123") == "msg-1"
    # persisted
    store2 = CursorStore(str(p))
    assert store2.get("123") == "msg-1"
    data = json.loads(p.read_text())
    assert data["channels"]["123"]["after"] == "msg-1"
    store.reset("123")
    assert store.get("123") is None
    store.set("1", "a")
    store.set("2", "b")
    store.reset()
    assert store.get("1") is None
    assert store.get("2") is None


def test_corrupt_file_recovers(tmp_path):
    p = tmp_path / "cursor.json"
    p.write_text("{not json")
    store = CursorStore(str(p))
    assert store.get("x") is None
    store.set("x", "y")
    assert store.get("x") == "y"
