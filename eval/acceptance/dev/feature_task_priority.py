"""
Acceptance tests for the task-priority feature.

These live in the MiniCoder host project at
eval/acceptance/dev/feature_task_priority.py, not inside
eval/feature_repo. That is intentional:

  hidden from the repository  ≠  hidden from the Agent during execution

We need the latter. The Agent workspace is a temporary copy of
eval/feature_repo. This file is copied into that workspace only after the
Agent run finishes, for offline scoring. A normal Agent trajectory cannot
read these tests.

Later Docker-based runs can strengthen host-level isolation further.

Adapted to feature_repo's real API:
- Task requires id; priority defaults to medium
- TaskBoard.open(path) / JsonStorage-backed dict storage
- Storage shape: {"next_id": int, "tasks": [...]}
"""

from __future__ import annotations

import json
from pathlib import Path

from taskboard.cli import main
from taskboard.models import Task
from taskboard.service import TaskBoard


def test_task_default_priority():
    task = Task(id=1, title="A")
    assert task.priority == "medium"


def test_old_storage_is_backward_compatible(tmp_path: Path):
    database = tmp_path / "tasks.json"
    database.write_text(
        json.dumps(
            {
                "next_id": 2,
                "tasks": [
                    {
                        "id": 1,
                        "title": "Old task",
                        "done": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    board = TaskBoard.open(database)
    tasks = board.list_tasks()

    assert len(tasks) == 1
    assert tasks[0].priority == "medium"


def test_priority_is_persisted(tmp_path: Path):
    database = tmp_path / "tasks.json"
    board = TaskBoard.open(database)

    task = board.add("Critical task", priority="high")
    assert task.priority == "high"

    raw = json.loads(database.read_text(encoding="utf-8"))
    assert raw["tasks"][0]["priority"] == "high"


def test_default_priority_is_medium(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "tasks.json")
    task = board.add("Normal task")
    assert task.priority == "medium"


def test_list_can_filter_by_priority(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "tasks.json")

    board.add("Low", priority="low")
    board.add("Medium", priority="medium")
    board.add("High", priority="high")

    tasks = board.list_tasks(priority="high")
    assert [task.title for task in tasks] == ["High"]


def test_invalid_priority_is_rejected(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "tasks.json")

    try:
        board.add("Invalid", priority="urgent")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid priority should raise ValueError.")


def test_cli_add_priority(tmp_path: Path):
    database = tmp_path / "tasks.json"

    result = main(
        [
            "--db",
            str(database),
            "add",
            "Critical",
            "--priority",
            "high",
        ]
    )
    assert result == 0

    board = TaskBoard.open(database)
    assert board.list_tasks()[0].priority == "high"


def test_cli_priority_filter(tmp_path: Path, capsys):
    database = tmp_path / "tasks.json"
    board = TaskBoard.open(database)
    board.add("Low task", priority="low")
    board.add("High task", priority="high")

    capsys.readouterr()
    result = main(
        [
            "--db",
            str(database),
            "list",
            "--priority",
            "high",
        ]
    )
    assert result == 0

    output = capsys.readouterr().out
    assert "High task" in output
    assert "Low task" not in output


def test_existing_complete_behavior_survives(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "tasks.json")
    board.add("Important", priority="high")

    completed = board.complete(1)
    assert completed.done is True
    assert completed.priority == "high"
