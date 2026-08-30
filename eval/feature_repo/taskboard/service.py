from __future__ import annotations

from pathlib import Path

from .models import Task
from .storage import JsonStorage


class TaskBoard:
    """In-memory task board backed by JsonStorage."""

    def __init__(self, storage: JsonStorage) -> None:
        self._storage = storage
        state = storage.load()
        self._next_id = int(state["next_id"])
        self._tasks = [
            Task.from_dict(item) for item in state["tasks"]
        ]

    @classmethod
    def open(cls, path: Path) -> "TaskBoard":
        return cls(JsonStorage(path))

    def add(self, title: str) -> Task:
        title = title.strip()
        if not title:
            raise ValueError("title must not be empty")

        task = Task(id=self._next_id, title=title, done=False)
        self._next_id += 1
        self._tasks.append(task)
        self._persist()
        return task

    def list_tasks(self) -> list[Task]:
        return list(self._tasks)

    def complete(self, task_id: int) -> Task:
        task = self._get(task_id)
        task.done = True
        self._persist()
        return task

    def remove(self, task_id: int) -> Task:
        task = self._get(task_id)
        self._tasks = [item for item in self._tasks if item.id != task_id]
        self._persist()
        return task

    def _get(self, task_id: int) -> Task:
        for task in self._tasks:
            if task.id == task_id:
                return task
        raise KeyError("task {} not found".format(task_id))

    def _persist(self) -> None:
        self._storage.save(
            {
                "next_id": self._next_id,
                "tasks": [task.to_dict() for task in self._tasks],
            }
        )
