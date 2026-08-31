from __future__ import annotations

from pathlib import Path

from atomicstore.store import JsonStore


def test_roundtrip(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"a": 1, "b": [2, 3]})
    assert store.load() == {"a": 1, "b": [2, 3]}


def test_missing_file_loads_empty(tmp_path: Path):
    store = JsonStore(tmp_path / "missing.json")
    assert store.load() == {}


def test_overwrite_replaces_contents(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"old": True})
    store.save({"new": True})
    assert store.load() == {"new": True}
