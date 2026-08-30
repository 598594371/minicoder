from __future__ import annotations

from pathlib import Path

from taskboard.models import Task
from taskboard.service import TaskBoard
from taskboard.storage import JsonStorage


def test_task_roundtrip():
    task = Task(id=1, title="write docs", done=False)
    restored = Task.from_dict(task.to_dict())
    assert restored == task


def test_storage_starts_empty(tmp_path: Path):
    path = tmp_path / "board.json"
    storage = JsonStorage(path)
    assert storage.load() == {"next_id": 1, "tasks": []}


def test_add_and_list(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "board.json")
    first = board.add("ship feature")
    second = board.add("write tests")

    assert first.id == 1
    assert second.id == 2
    assert [task.title for task in board.list_tasks()] == [
        "ship feature",
        "write tests",
    ]


def test_complete_and_remove(tmp_path: Path):
    board = TaskBoard.open(tmp_path / "board.json")
    task = board.add("review PR")
    board.complete(task.id)
    assert board.list_tasks()[0].done is True

    board.remove(task.id)
    assert board.list_tasks() == []


def test_persist_across_reopen(tmp_path: Path):
    path = tmp_path / "board.json"
    board = TaskBoard.open(path)
    board.add("persist me")

    reopened = TaskBoard.open(path)
    tasks = reopened.list_tasks()
    assert len(tasks) == 1
    assert tasks[0].title == "persist me"
    assert tasks[0].done is False
