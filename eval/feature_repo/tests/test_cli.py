from __future__ import annotations

from pathlib import Path

from taskboard.cli import main


def test_cli_add_and_list(tmp_path: Path, capsys):
    db = tmp_path / "board.json"

    assert main(["--db", str(db), "add", "first task"]) == 0
    assert main(["--db", str(db), "add", "second task"]) == 0
    assert main(["--db", str(db), "list"]) == 0

    output = capsys.readouterr().out
    assert "#1 first task" in output
    assert "#2 second task" in output


def test_cli_done_and_remove(tmp_path: Path, capsys):
    db = tmp_path / "board.json"

    assert main(["--db", str(db), "add", "cleanup"]) == 0
    assert main(["--db", str(db), "done", "1"]) == 0
    assert main(["--db", str(db), "list"]) == 0
    listed = capsys.readouterr().out
    assert "[x] #1 cleanup" in listed

    assert main(["--db", str(db), "remove", "1"]) == 0
    assert main(["--db", str(db), "list"]) == 0
    assert "No tasks." in capsys.readouterr().out


def test_cli_rejects_empty_title(tmp_path: Path):
    db = tmp_path / "board.json"
    assert main(["--db", str(db), "add", "   "]) == 1
