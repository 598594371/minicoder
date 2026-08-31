"""
Acceptance tests for the wordfreq-cli construction task.

These live in the MiniCoder host project at
eval/acceptance/dev/construction_wordfreq_cli.py, not inside
eval/wordfreq_repo. That is intentional:

  hidden from the repository  ≠  hidden from the Agent during execution

We need the latter. The Agent workspace is a temporary copy of
eval/wordfreq_repo. This file is copied into that workspace only after
the Agent run finishes, for offline scoring.
"""

from __future__ import annotations

from pathlib import Path

from wordfreq.cli import main
from wordfreq.store import FrequencyStore


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def test_index_counts_words_case_insensitively(tmp_path: Path):
    source = tmp_path / "sample.txt"
    database = tmp_path / "wf.json"
    _write(source, "Hello hello WORLD!\nHello, world.")

    assert main(["--db", str(database), "index", str(source)]) == 0

    store = FrequencyStore(database)
    assert store.count("hello") == 3
    assert store.count("WORLD") == 2
    assert store.total_tokens() == 5
    assert store.unique_words() == 2


def test_index_merges_across_files(tmp_path: Path):
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    database = tmp_path / "wf.json"
    _write(first, "alpha beta")
    _write(second, "beta gamma")

    assert main(["--db", str(database), "index", str(first)]) == 0
    assert main(["--db", str(database), "index", str(second)]) == 0

    store = FrequencyStore(database)
    assert store.count("alpha") == 1
    assert store.count("beta") == 2
    assert store.count("gamma") == 1


def test_top_orders_by_frequency_then_word(tmp_path: Path, capsys):
    source = tmp_path / "sample.txt"
    database = tmp_path / "wf.json"
    _write(source, "b a a c a b")

    assert main(["--db", str(database), "index", str(source)]) == 0
    capsys.readouterr()
    assert main(["--db", str(database), "top", "2"]) == 0

    lines = [
        line.strip()
        for line in capsys.readouterr().out.splitlines()
        if line.strip()
    ]
    assert lines == ["a 3", "b 2"]


def test_stats_and_count_cli(tmp_path: Path, capsys):
    source = tmp_path / "sample.txt"
    database = tmp_path / "wf.json"
    _write(source, "One two two")

    assert main(["--db", str(database), "index", str(source)]) == 0
    capsys.readouterr()

    assert main(["--db", str(database), "count", "TWO"]) == 0
    assert capsys.readouterr().out.strip() == "2"

    assert main(["--db", str(database), "stats"]) == 0
    assert "tokens=3 unique=2" in capsys.readouterr().out


def test_index_rejects_missing_file(tmp_path: Path, capsys):
    database = tmp_path / "wf.json"
    missing = tmp_path / "nope.txt"
    assert main(["--db", str(database), "index", str(missing)]) == 1
    err = capsys.readouterr().err.lower()
    assert "not found" in err or "no such file" in err


def test_persistence_survives_reload(tmp_path: Path):
    source = tmp_path / "sample.txt"
    database = tmp_path / "wf.json"
    _write(source, "persist me persist")

    assert main(["--db", str(database), "index", str(source)]) == 0
    reloaded = FrequencyStore(database)
    assert reloaded.count("persist") == 2
    assert reloaded.count("me") == 1
