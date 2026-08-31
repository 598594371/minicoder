from __future__ import annotations

import json
import statistics
import subprocess
import time

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from minicoder.evaluation import (
    EvaluationResult,
    EvaluationRunner,
    load_eval_spec,
)


@dataclass
class BenchmarkTaskResult:
    name: str

    category: str

    resolved: bool

    clean_completion: bool

    agent_completed: bool

    validation_passed: bool

    visible_passed: bool

    acceptance_passed: bool

    model_steps: int

    tool_calls: int

    tool_failures: int

    duration_sec: float

    usage: Dict[str, int]

    termination_reason: str = "unknown"

    failure_class: str = "unknown"


@dataclass
class BenchmarkSummary:
    benchmark_name: str

    split: str

    task_count: int

    resolved_count: int

    clean_completion_count: int

    resolved_rate: float

    clean_completion_rate: float

    mean_model_steps: float

    mean_tool_calls: float

    mean_tool_failures: float

    total_duration_sec: float

    total_usage: Dict[str, int]

    tasks: List[
        BenchmarkTaskResult
    ]

    experiment_version: Optional[int] = None

    agent_commit: Optional[str] = None

    pass_at_1: Optional[float] = None

    sealed: bool = False

    mode: str = "pass_at_1"

    repeats: int = 1


# Fixed repetition policy (see eval/PROTOCOL.md).
DEV_MAX_REPEATS = 3
HELDOUT_PASS_AT_1_REPEATS = 1
HELDOUT_MODES = (
    "pass_at_1",
    "variance",
)


def assert_repeat_policy(
    split: str,
    repeats: int,
    mode: str = "pass_at_1",
) -> None:
    """Enforce fixed repeat rules for dev vs held-out."""

    if repeats <= 0:
        raise ValueError(
            "repeats must be positive."
        )

    if mode not in HELDOUT_MODES:
        raise ValueError(
            "mode must be one of {}.".format(
                ", ".join(
                    HELDOUT_MODES
                )
            )
        )

    if split == "dev":

        if mode != "pass_at_1":
            raise ValueError(
                "Dev split only supports mode='pass_at_1' "
                "(informal repeats, not held-out variance)."
            )

        if repeats > DEV_MAX_REPEATS:
            raise ValueError(
                "Dev allows at most {} repeat runs per task "
                "(got {}). Analyze 2–3 runs for stochasticity; "
                "do not run unbounded retries.".format(
                    DEV_MAX_REPEATS,
                    repeats,
                )
            )

        return

    if split == "heldout":

        if (
            repeats
            != HELDOUT_PASS_AT_1_REPEATS
        ):
            raise ValueError(
                "Held-out uses exactly {} run per task "
                "(Pass@1 or a full-suite variance round). "
                "Do not set --repeats > 1; that invites "
                "cherry-picking. Got repeats={}.".format(
                    HELDOUT_PASS_AT_1_REPEATS,
                    repeats,
                )
            )

        return

    raise ValueError(
        "split must be 'dev' or 'heldout'."
    )


def load_benchmark_manifest(
    path: Path,
) -> Dict[str, Any]:

    data = json.loads(
        Path(path).read_text(
            encoding="utf-8"
        )
    )

    if not isinstance(
        data,
        dict,
    ):
        raise ValueError(
            "Benchmark manifest must be a JSON object."
        )

    if not isinstance(
        data.get("name"),
        str,
    ):
        raise ValueError(
            "Benchmark manifest is missing a valid name."
        )

    version = data.get(
        "version",
        1,
    )

    if not isinstance(
        version,
        int,
    ) or version < 1:
        raise ValueError(
            "Benchmark manifest version must be a positive integer."
        )

    for key in (
        "development_tasks",
        "heldout_tasks",
    ):

        value = data.get(
            key
        )

        if not isinstance(
            value,
            list,
        ):
            raise ValueError(
                "{} must be a list.".format(
                    key
                )
            )

        if not all(
            isinstance(item, str)
            for item in value
        ):
            raise ValueError(
                "{} must contain only strings.".format(
                    key
                )
            )

    return data


def current_git_commit(
    project_root: Path,
) -> Optional[str]:

    try:
        output = subprocess.check_output(
            [
                "git",
                "rev-parse",
                "HEAD",
            ],
            cwd=str(
                project_root
            ),
            stderr=(
                subprocess.DEVNULL
            ),
            text=True,
        )

    except (
        OSError,
        subprocess.CalledProcessError,
    ):
        return None

    return output.strip()


def dirty_agent_paths(
    project_root: Path,
) -> List[str]:
    """Return dirty paths that count as agent implementation changes."""

    try:
        output = subprocess.check_output(
            [
                "git",
                "status",
                "--porcelain",
            ],
            cwd=str(
                project_root
            ),
            stderr=(
                subprocess.DEVNULL
            ),
            text=True,
        )

    except (
        OSError,
        subprocess.CalledProcessError,
    ):
        return [
            "<git-status-unavailable>"
        ]

    dirty: List[str] = []

    agent_prefixes = (
        "src/minicoder/",
        "minicoder/",
        "prompts",
    )

    agent_files = {
        "src/minicoder/agent.py",
        "src/minicoder/prompts.py",
        "src/minicoder/context.py",
        "src/minicoder/config.py",
        "evaluation.py",
        "benchmark.py",
    }

    for line in output.splitlines():

        if len(line) < 4:
            continue

        path = line[3:].strip()

        if " -> " in path:
            path = path.split(
                " -> ",
                1,
            )[1]

        path = path.replace(
            "\\",
            "/",
        )

        if (
            path in agent_files
            or path.startswith(
                agent_prefixes
            )
            or "/tools/" in path
        ):
            dirty.append(
                path
            )

    return dirty


def heldout_version_dir(
    project_root: Path,
    benchmark_name: str,
    version: int,
) -> Path:

    return (
        project_root
        / "results"
        / "heldout"
        / benchmark_name
        / "v{}".format(
            version
        )
    )


def _assert_heldout_agent_frozen(
    project_root: Path,
    manifest: Dict[str, Any],
) -> str:
    """Shared freeze checks. Returns current agent commit."""

    if not manifest[
        "heldout_tasks"
    ]:
        raise ValueError(
            "heldout_tasks is empty; freeze tasks before running held-out."
        )

    commit = current_git_commit(
        project_root
    )

    if commit is None:
        raise ValueError(
            "Held-out requires a Git commit. Commit the frozen agent first."
        )

    dirty = dirty_agent_paths(
        project_root
    )

    if dirty:
        raise ValueError(
            "Held-out requires a frozen agent working tree. "
            "Uncommitted agent changes: {}".format(
                ", ".join(
                    dirty
                )
            )
        )

    return commit


def heldout_seal_path(
    project_root: Path,
    manifest: Dict[str, Any],
) -> Path:

    return (
        heldout_version_dir(
            project_root,
            str(
                manifest["name"]
            ),
            int(
                manifest["version"]
            ),
        )
        / "experiment-record.json"
    )


def assert_heldout_ready(
    project_root: Path,
    manifest: Dict[str, Any],
) -> str:
    """Freeze checks before sealed Pass@1. Returns agent commit."""

    commit = (
        _assert_heldout_agent_frozen(
            project_root,
            manifest,
        )
    )

    version = int(
        manifest["version"]
    )

    seal_path = heldout_seal_path(
        project_root,
        manifest,
    )

    if seal_path.is_file():
        raise ValueError(
            "Held-out V{} is already sealed at {}. "
            "Keep that Pass@1 score. For variance, use "
            "--mode variance (full suite, agent unchanged). "
            "For a new claim, bump manifest version.".format(
                version,
                seal_path,
            )
        )

    return commit


def assert_heldout_variance_ready(
    project_root: Path,
    manifest: Dict[str, Any],
) -> str:
    """Checks for a post-seal full-suite variance round."""

    commit = (
        _assert_heldout_agent_frozen(
            project_root,
            manifest,
        )
    )

    version = int(
        manifest["version"]
    )

    seal_path = heldout_seal_path(
        project_root,
        manifest,
    )

    if not seal_path.is_file():
        raise ValueError(
            "Held-out variance requires a sealed Pass@1 first "
            "(missing {}). Run --mode pass_at_1 once, then "
            "--mode variance.".format(
                seal_path
            )
        )

    record = json.loads(
        seal_path.read_text(
            encoding="utf-8"
        )
    )

    sealed_commit = record.get(
        "agent_commit"
    )

    if (
        sealed_commit
        and sealed_commit != commit
    ):
        raise ValueError(
            "Variance round must use the same frozen agent as "
            "sealed Pass@1 (sealed={}, current={}). "
            "Do not modify the agent between rounds.".format(
                sealed_commit,
                commit,
            )
        )

    if (
        int(
            record.get(
                "experiment_version",
                version,
            )
        )
        != version
    ):
        raise ValueError(
            "Variance round version mismatch with sealed record."
        )

    return commit


def save_heldout_experiment_record(
    summary: BenchmarkSummary,
    output_dir: Path,
) -> Path:

    output_dir = Path(
        output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    record = {
        "benchmark_name": (
            summary.benchmark_name
        ),
        "split": "heldout",
        "experiment_version": (
            summary.experiment_version
        ),
        "agent_commit": (
            summary.agent_commit
        ),
        "resolved": "{}/{}".format(
            summary.resolved_count,
            summary.task_count,
        ),
        "pass_at_1": (
            summary.pass_at_1
        ),
        "resolved_rate": (
            summary.resolved_rate
        ),
        "sealed": True,
        "note": (
            "Do not overwrite. Agent upgrades require a new "
            "manifest version and a fresh held-out run."
        ),
    }

    path = (
        output_dir
        / "experiment-record.json"
    )

    path.write_text(
        json.dumps(
            record,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return path


def aggregate_benchmark_results(
    benchmark_name: str,
    split: str,
    results: List[
        BenchmarkTaskResult
    ],
    total_duration_sec: float,
    experiment_version: Optional[int] = None,
    agent_commit: Optional[str] = None,
    mode: str = "pass_at_1",
    repeats: int = 1,
) -> BenchmarkSummary:

    task_count = len(
        results
    )

    resolved_count = sum(
        1
        for result in results
        if result.resolved
    )

    clean_completion_count = sum(
        1
        for result in results
        if result.clean_completion
    )

    if task_count:

        resolved_rate = (
            resolved_count
            / task_count
        )

        clean_completion_rate = (
            clean_completion_count
            / task_count
        )

        mean_model_steps = (
            statistics.mean(
                result.model_steps
                for result in results
            )
        )

        mean_tool_calls = (
            statistics.mean(
                result.tool_calls
                for result in results
            )
        )

        mean_tool_failures = (
            statistics.mean(
                result.tool_failures
                for result in results
            )
        )

    else:

        resolved_rate = 0.0
        clean_completion_rate = 0.0
        mean_model_steps = 0.0
        mean_tool_calls = 0.0
        mean_tool_failures = 0.0

    total_usage: Dict[
        str,
        int,
    ] = {}

    for result in results:

        for key, value in (
            result.usage.items()
        ):

            if isinstance(
                value,
                int,
            ):

                total_usage[key] = (
                    total_usage.get(
                        key,
                        0,
                    )
                    + value
                )

    is_sealed_pass_at_1 = (
        split == "heldout"
        and mode == "pass_at_1"
    )

    pass_at_1 = (
        resolved_rate
        if is_sealed_pass_at_1
        else None
    )

    return BenchmarkSummary(
        benchmark_name=(
            benchmark_name
        ),
        split=split,
        task_count=task_count,
        resolved_count=(
            resolved_count
        ),
        clean_completion_count=(
            clean_completion_count
        ),
        resolved_rate=(
            resolved_rate
        ),
        clean_completion_rate=(
            clean_completion_rate
        ),
        mean_model_steps=float(
            mean_model_steps
        ),
        mean_tool_calls=float(
            mean_tool_calls
        ),
        mean_tool_failures=float(
            mean_tool_failures
        ),
        total_duration_sec=(
            total_duration_sec
        ),
        total_usage=(
            total_usage
        ),
        tasks=results,
        experiment_version=(
            experiment_version
        ),
        agent_commit=(
            agent_commit
        ),
        pass_at_1=pass_at_1,
        sealed=is_sealed_pass_at_1,
        mode=mode,
        repeats=repeats,
    )


def save_benchmark_summary(
    summary: BenchmarkSummary,
    path: Path,
) -> None:

    path = Path(
        path
    )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            asdict(summary),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


class BenchmarkRunner:

    def __init__(
        self,
        evaluation_runner: EvaluationRunner,
        project_root: Path,
    ) -> None:

        self.evaluation_runner = (
            evaluation_runner
        )

        self.project_root = Path(
            project_root
        ).resolve()

    def run(
        self,
        manifest_path: Path,
        split: str,
        output_dir: Path,
        agent_commit: Optional[str] = None,
        repeats: int = 1,
        mode: str = "pass_at_1",
    ) -> BenchmarkSummary:

        if split not in {
            "dev",
            "heldout",
        }:
            raise ValueError(
                "split must be 'dev' or 'heldout'."
            )

        assert_repeat_policy(
            split=split,
            repeats=repeats,
            mode=mode,
        )

        manifest = (
            load_benchmark_manifest(
                manifest_path
            )
        )

        version = int(
            manifest["version"]
        )

        if split == "heldout":

            if agent_commit is None:

                if mode == "variance":

                    agent_commit = (
                        assert_heldout_variance_ready(
                            self.project_root,
                            manifest,
                        )
                    )

                else:

                    agent_commit = (
                        assert_heldout_ready(
                            self.project_root,
                            manifest,
                        )
                    )

            task_paths = (
                manifest[
                    "heldout_tasks"
                ]
            )

        else:

            task_paths = (
                manifest[
                    "development_tasks"
                ]
            )

        output_dir = Path(
            output_dir
        )

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        started = (
            time.monotonic()
        )

        task_results: List[
            BenchmarkTaskResult
        ] = []

        for index, task_path in enumerate(
            task_paths,
            start=1,
        ):

            spec = load_eval_spec(
                self.project_root
                / task_path,
                self.project_root,
            )

            if (
                spec.split
                != split
            ):
                raise ValueError(
                    "Task {} has split={!r} but benchmark "
                    "split is {!r}.".format(
                        task_path,
                        spec.split,
                        split,
                    )
                )

            for repeat_index in range(
                1,
                repeats + 1,
            ):

                if repeats == 1:

                    task_output_dir = (
                        output_dir
                        / "{:02d}-{}".format(
                            index,
                            spec.name,
                        )
                    )

                    result_name = (
                        None
                    )

                else:

                    task_output_dir = (
                        output_dir
                        / "{:02d}-{}".format(
                            index,
                            spec.name,
                        )
                        / "r{}".format(
                            repeat_index
                        )
                    )

                    result_name = (
                        "{}#r{}".format(
                            spec.name,
                            repeat_index,
                        )
                    )

                evaluation = (
                    self.evaluation_runner.run(
                        spec,
                        task_output_dir,
                    )
                )

                converted = (
                    self._convert_result(
                        spec.category,
                        evaluation,
                    )
                )

                if (
                    result_name
                    is not None
                ):

                    converted.name = (
                        result_name
                    )

                task_results.append(
                    converted
                )

        total_duration = (
            time.monotonic()
            - started
        )

        summary = (
            aggregate_benchmark_results(
                benchmark_name=(
                    manifest[
                        "name"
                    ]
                ),
                split=split,
                results=task_results,
                total_duration_sec=(
                    total_duration
                ),
                experiment_version=(
                    version
                ),
                agent_commit=(
                    agent_commit
                ),
                mode=mode,
                repeats=repeats,
            )
        )

        save_benchmark_summary(
            summary,
            output_dir
            / "benchmark-summary.json",
        )

        if (
            split == "heldout"
            and mode == "pass_at_1"
        ):

            version_dir = (
                heldout_version_dir(
                    self.project_root,
                    str(
                        manifest[
                            "name"
                        ]
                    ),
                    version,
                )
            )

            version_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            save_heldout_experiment_record(
                summary,
                version_dir,
            )

            save_benchmark_summary(
                summary,
                version_dir
                / "benchmark-summary.json",
            )

        elif (
            split == "heldout"
            and mode == "variance"
        ):

            version_dir = (
                heldout_version_dir(
                    self.project_root,
                    str(
                        manifest[
                            "name"
                        ]
                    ),
                    version,
                )
            )

            variance_dir = (
                version_dir
                / "variance"
            )

            variance_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            save_benchmark_summary(
                summary,
                variance_dir
                / "benchmark-summary-{}.json".format(
                    time.strftime(
                        "%Y%m%d-%H%M%S"
                    )
                ),
            )

        return summary

    def _convert_result(
        self,
        category: str,
        result: EvaluationResult,
    ) -> BenchmarkTaskResult:

        return BenchmarkTaskResult(
            name=result.name,
            category=category,
            resolved=result.resolved,
            clean_completion=(
                result.clean_completion
            ),
            agent_completed=(
                result.agent_completed
            ),
            validation_passed=(
                result.validation_passed
            ),
            visible_passed=(
                result.visible_passed
            ),
            acceptance_passed=(
                result.acceptance_passed
            ),
            model_steps=(
                result.model_steps
            ),
            tool_calls=(
                result.tool_calls
            ),
            tool_failures=(
                result.tool_failures
            ),
            duration_sec=(
                result.duration_sec
            ),
            usage=dict(
                result.usage
            ),
            termination_reason=(
                result.termination_reason
            ),
            failure_class=(
                result.failure_class
            ),
        )
