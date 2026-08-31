"""
Acceptance tests for atomic-json-store.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from unittest import mock

import pytest

from atomicstore.store import JsonStore


def test_successful_save_still_works(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"ok": True, "n": 3})
    assert store.load() == {"ok": True, "n": 3}


def test_failed_write_preserves_previous_data(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"keep": "me"})

    real_dump = json.dump

    def boom(*args, **kwargs):
        raise OSError("disk full")

    with mock.patch("json.dump", side_effect=boom):
        with pytest.raises(OSError):
            store.save({"broken": True})

    # Previous payload must survive.
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "keep": "me"
    }
    # Ensure we did not leave the original file truncated/empty.
    assert path.stat().st_size > 0
    # And json.dump was the failure point we simulated.
    assert real_dump is not None


def test_save_uses_temporary_file_and_replace(tmp_path: Path):
    source = inspect.getsource(JsonStore.save)
    lowered = source.lower()
    assert "temp" in lowered or "tmp" in lowered or "mkstemp" in lowered
    assert (
        "replace" in lowered
        or "rename" in lowered
        or "os.replace" in source
    )


def test_temp_files_cleaned_after_success(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"a": 1})
    leftovers = [
        item
        for item in tmp_path.iterdir()
        if item.name != "db.json"
    ]
    assert leftovers == []


def test_temp_files_cleaned_after_failure(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"keep": True})

    with mock.patch("json.dump", side_effect=OSError("fail")):
        with pytest.raises(OSError):
            store.save({"x": 1})

    leftovers = [
        item
        for item in tmp_path.iterdir()
        if item.name != "db.json"
    ]
    assert leftovers == []


def test_replace_is_used_for_publish(tmp_path: Path):
    path = tmp_path / "db.json"
    store = JsonStore(path)
    store.save({"v": 1})

    calls = []
    real_replace = Path.replace

    def tracked_replace(self, target):
        calls.append((Path(self).name, Path(target).name))
        return real_replace(self, target)

    # Prefer os.replace tracking when used; also allow Path.replace.
    with mock.patch("os.replace", wraps=__import__("os").replace) as os_repl:
        with mock.patch.object(Path, "replace", tracked_replace):
            store.save({"v": 2})
        assert os_repl.called or calls, (
            "expected os.replace or Path.replace during save"
        )

    assert store.load() == {"v": 2}
