from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class TaskSpec:
    """
    Information that may be exposed
    to the agent.
    """

    instance_id: str

    source_dir: Path

    problem_statement: str

    visible_test_command: tuple[str, ...] = (
        "python",
        "-m",
        "pytest",
        "-q",
    )

    timeout_sec: int = 30

    tags: tuple[str, ...] = field(
        default_factory=tuple
    )


@dataclass(frozen=True)
class EvaluationSpec:
    """
    Private evaluator-only information.

    Never pass this object to the agent.
    """

    instance_id: str

    private_test_files: tuple[Path, ...] = field(
        default_factory=tuple
    )