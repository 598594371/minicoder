from __future__ import annotations

from pathlib import Path

from userval.cli import main


def test_cli_create_and_list(tmp_path: Path, capsys):
    database = tmp_path / "users.json"

    assert (
        main(
            [
                "--db",
                str(database),
                "create",
                "erin",
                "erin@example.com",
                "25",
            ]
        )
        == 0
    )
    assert main(["--db", str(database), "list"]) == 0

    output = capsys.readouterr().out
    assert "#1 erin <erin@example.com> age=25" in output


def test_cli_rejects_invalid_create(tmp_path: Path):
    database = tmp_path / "users.json"
    assert (
        main(
            [
                "--db",
                str(database),
                "create",
                "x",
                "bad",
                "10",
            ]
        )
        == 1
    )
