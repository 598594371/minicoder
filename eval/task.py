from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


EVAL_ROOT = Path(__file__).resolve().parent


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


def load_taskboard_priority_task() -> tuple[TaskSpec, EvaluationSpec]:
    """
    Feature-addition task: extend TaskBoard with priorities.

    The workspace starts green. There is no failing test hinting
    at the solution — the agent must read the requirement and
    explore the multi-file CLI itself.

    Returns (agent-visible TaskSpec, evaluator-only EvaluationSpec).
    """

    source_dir = EVAL_ROOT / "feature_repo"
    problem_path = source_dir / "PROBLEM.txt"
    instance_id = "taskboard-priority"

    task = TaskSpec(
        instance_id=instance_id,
        source_dir=source_dir,
        problem_statement=problem_path.read_text(
            encoding="utf-8"
        ).strip(),
        visible_test_command=(
            "python",
            "-m",
            "pytest",
            "-q",
        ),
        timeout_sec=60,
        tags=(
            "feature",
            "cli",
            "multi-file",
            "tests",
        ),
    )

    evaluation = EvaluationSpec(
        instance_id=instance_id,
        private_test_files=(
            EVAL_ROOT
            / "private_tests"
            / "test_taskboard_priority.py",
        ),
    )

    return task, evaluation