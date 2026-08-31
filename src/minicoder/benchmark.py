from __future__ import annotations

import json
import statistics
import time

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List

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


def aggregate_benchmark_results(
    benchmark_name: str,
    split: str,
    results: List[
        BenchmarkTaskResult
    ],
    total_duration_sec: float,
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
    ) -> BenchmarkSummary:

        if split not in {
            "dev",
            "heldout",
        }:
            raise ValueError(
                "split must be 'dev' or 'heldout'."
            )

        manifest = (
            load_benchmark_manifest(
                manifest_path
            )
        )

        if split == "dev":

            task_paths = (
                manifest[
                    "development_tasks"
                ]
            )

        else:

            task_paths = (
                manifest[
                    "heldout_tasks"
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

            task_output_dir = (
                output_dir
                / "{:02d}-{}".format(
                    index,
                    spec.name,
                )
            )

            evaluation = (
                self.evaluation_runner.run(
                    spec,
                    task_output_dir,
                )
            )

            task_results.append(
                self._convert_result(
                    spec.category,
                    evaluation,
                )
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
            )
        )

        save_benchmark_summary(
            summary,
            output_dir
            / "benchmark-summary.json",
        )

        return summary

    def _convert_result(
        self,
        category: str,
        result: EvaluationResult,
    ) -> BenchmarkTaskResult:

        resolved = (
            result.visible_passed
            and result.acceptance_passed
        )

        clean_completion = (
            result.agent_completed
            and result.validation_passed
            and result.acceptance_passed
        )

        return BenchmarkTaskResult(
            name=result.name,
            category=category,
            resolved=resolved,
            clean_completion=(
                clean_completion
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
        )
