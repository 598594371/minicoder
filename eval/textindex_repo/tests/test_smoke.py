from __future__ import annotations

from pathlib import Path

import pytest

from textindex.cli import main
from textindex.store import TextIndex


def test_empty_stats(tmp_path: Path):
    index = TextIndex(tmp_path / "idx.json")
    assert index.indexed_files() == 0
    assert index.total_lines() == 0


def test_cli_stats_empty(tmp_path: Path, capsys):
    database = tmp_path / "idx.json"
    assert main(["--db", str(database), "stats"]) == 0
    assert "files=0 lines=0" in capsys.readouterr().out


def test_search_rejects_empty_query(tmp_path: Path):
    index = TextIndex(tmp_path / "idx.json")
    with pytest.raises(ValueError):
        index.search("  ")


def test_index_rejects_missing_file(tmp_path: Path, capsys):
    database = tmp_path / "idx.json"
    missing = tmp_path / "missing.txt"
    assert main(["--db", str(database), "index", str(missing)]) == 1
    assert "not found" in capsys.readouterr().err.lower()
