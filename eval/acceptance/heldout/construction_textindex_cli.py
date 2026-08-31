"""
Acceptance tests for textindex-cli.
"""

from __future__ import annotations

from pathlib import Path

from textindex.cli import main
from textindex.store import TextIndex


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def test_index_and_search_case_insensitive(tmp_path: Path, capsys):
    source = tmp_path / "notes.txt"
    database = tmp_path / "idx.json"
    _write(source, "Hello World\nOther line\nHELLO again\n")

    assert main(["--db", str(database), "index", str(source)]) == 0
    capsys.readouterr()
    assert main(["--db", str(database), "search", "hello"]) == 0
    output = capsys.readouterr().out
    assert "Hello World" in output
    assert "HELLO again" in output
    assert "Other line" not in output


def test_reindex_same_path_replaces_lines(tmp_path: Path):
    source = tmp_path / "notes.txt"
    database = tmp_path / "idx.json"
    _write(source, "one\n")
    assert main(["--db", str(database), "index", str(source)]) == 0
    _write(source, "two\nthree\n")
    assert main(["--db", str(database), "index", str(source)]) == 0

    index = TextIndex(database)
    assert index.indexed_files() == 1
    assert index.total_lines() == 2
    assert index.search("one") == []
    assert index.search("two") == ["two"]


def test_stats_cli(tmp_path: Path, capsys):
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    database = tmp_path / "idx.json"
    _write(first, "a\nb\n")
    _write(second, "c\n")
    assert main(["--db", str(database), "index", str(first)]) == 0
    assert main(["--db", str(database), "index", str(second)]) == 0
    capsys.readouterr()
    assert main(["--db", str(database), "stats"]) == 0
    assert "files=2 lines=3" in capsys.readouterr().out


def test_persistence(tmp_path: Path):
    source = tmp_path / "notes.txt"
    database = tmp_path / "idx.json"
    _write(source, "persist me\n")
    assert main(["--db", str(database), "index", str(source)]) == 0
    reloaded = TextIndex(database)
    assert reloaded.search("PERSIST") == ["persist me"]


def test_index_rejects_missing_file(tmp_path: Path, capsys):
    database = tmp_path / "idx.json"
    missing = tmp_path / "nope.txt"
    assert main(["--db", str(database), "index", str(missing)]) == 1
    assert "not found" in capsys.readouterr().err.lower()
