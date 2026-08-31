from __future__ import annotations

from pathlib import Path

import pytest

from wordfreq.cli import main
from wordfreq.store import FrequencyStore


def test_empty_store_stats(tmp_path: Path):
    store = FrequencyStore(tmp_path / "wf.json")
    assert store.total_tokens() == 0
    assert store.unique_words() == 0
    assert store.count("hello") == 0
    assert store.top(5) == []


def test_cli_stats_on_empty_db(tmp_path: Path, capsys):
    database = tmp_path / "wf.json"
    assert main(["--db", str(database), "stats"]) == 0
    assert "tokens=0 unique=0" in capsys.readouterr().out


def test_cli_count_missing_word_is_zero(tmp_path: Path, capsys):
    database = tmp_path / "wf.json"
    assert main(["--db", str(database), "count", "alpha"]) == 0
    assert capsys.readouterr().out.strip() == "0"


def test_cli_rejects_empty_word(tmp_path: Path):
    database = tmp_path / "wf.json"
    assert main(["--db", str(database), "count", "   "]) == 1


def test_top_rejects_non_positive_limit(tmp_path: Path):
    store = FrequencyStore(tmp_path / "wf.json")
    with pytest.raises(ValueError):
        store.top(0)
