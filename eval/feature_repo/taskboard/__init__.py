"""TaskBoard — a tiny CLI task manager."""

from .models import Task
from .service import TaskBoard

__all__ = [
    "Task",
    "TaskBoard",
]
