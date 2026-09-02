from __future__ import annotations

import json
import statistics

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from minicoder.cost import (
    CostRow,
    cost_rows_from_summary,
    format_cost_table,
    summarize_cost_rows,
)


@dataclass
class SuiteRoundStats:
    """One suite-level round (Pass@1 or variance)."""

    label: str

    path: str

    mode: str

    resolved_count: int

    task_count: int

    resolved_rate: float

    total_duration_sec: float

    total_tokens: int

    mean_model_steps: float

    mean_tool_calls: float

    tasks: Dict[str, bool] = field(
        default_factory=dict
    )


@dataclass
class TaskVarianceStats:
    """Per-task outcomes across suite rounds."""

    name: str

    successes: int

    attempts: int

    success_rate: float

    mean_duration_sec: float

    mean_total_tokens: float

    mean_model_steps: float


@dataclass
class MultiRoundReport:
    """Aggregated Pass@1 + variance rounds."""

    rounds: List[SuiteRoundStats]

    mean_resolved_rate: float

    stdev_resolved_rate: Optional[float]

    mean_total_tokens: float

    mean_duration_sec: float

    task_stats: List[TaskVarianceStats]

    unstable_tasks: List[str]


def load_summary(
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
            "Summary must be a JSON object: {}".format(
                path
            )
        )

    return data


def _round_from_summary(
    summary: Dict[str, Any],
    path: Path,
    label: Optional[str] = None,
) -> SuiteRoundStats:

    tasks = summary.get("tasks") or []

    task_map: Dict[str, bool] = {}

    if isinstance(
        tasks,
        list,
    ):

        for task in tasks:

            if not isinstance(
                task,
                dict,
            ):
                continue

            name = task.get("name")

            resolved = task.get(
                "resolved"
            )

            if isinstance(
                name,
                str,
            ) and isinstance(
                resolved,
                bool,
            ):
                task_map[name] = resolved

    usage = summary.get(
        "total_usage"
    ) or {}

    total_tokens = 0

    if isinstance(
        usage,
        dict,
    ):
        value = usage.get(
            "total_tokens"
        )

        if isinstance(
            value,
            int,
        ):
            total_tokens = value

    mode = summary.get(
        "mode",
        "unknown",
    )

    if not isinstance(
        mode,
        str,
    ):
        mode = "unknown"

    return SuiteRoundStats(
        label=label
        or path.stem,
        path=str(path),
        mode=mode,
        resolved_count=int(
            summary.get(
                "resolved_count",
                0,
            )
            or 0
        ),
        task_count=int(
            summary.get(
                "task_count",
                0,
            )
            or 0
        ),
        resolved_rate=float(
            summary.get(
                "resolved_rate",
                0.0,
            )
            or 0.0
        ),
        total_duration_sec=float(
            summary.get(
                "total_duration_sec",
                0.0,
            )
            or 0.0
        ),
        total_tokens=total_tokens,
        mean_model_steps=float(
            summary.get(
                "mean_model_steps",
                0.0,
            )
            or 0.0
        ),
        mean_tool_calls=float(
            summary.get(
                "mean_tool_calls",
                0.0,
            )
            or 0.0
        ),
        tasks=task_map,
    )


def aggregate_suite_rounds(
    summaries: Sequence[
        Dict[str, Any]
    ],
    paths: Optional[
        Sequence[Path]
    ] = None,
    labels: Optional[
        Sequence[str]
    ] = None,
) -> MultiRoundReport:
    """
    Aggregate multiple full-suite summaries.

    Use Pass@1 + variance rounds (or more) to report mean±stdev
    resolved rate and per-task stability without cherry-picking.
    """

    if not summaries:
        raise ValueError(
            "Need at least one suite summary."
        )

    rounds: List[SuiteRoundStats] = []

    for index, summary in enumerate(
        summaries
    ):

        path = (
            Path(paths[index])
            if paths is not None
            and index < len(paths)
            else Path(
                "summary-{}.json".format(
                    index + 1
                )
            )
        )

        label = None

        if (
            labels is not None
            and index < len(labels)
        ):
            label = labels[index]

        rounds.append(
            _round_from_summary(
                summary,
                path,
                label=label,
            )
        )

    rates = [
        round_.resolved_rate
        for round_ in rounds
    ]

    mean_rate = statistics.mean(
        rates
    )

    stdev_rate: Optional[float]

    if len(rates) >= 2:
        stdev_rate = statistics.stdev(
            rates
        )
    else:
        stdev_rate = None

    mean_tokens = statistics.mean(
        round_.total_tokens
        for round_ in rounds
    )

    mean_duration = statistics.mean(
        round_.total_duration_sec
        for round_ in rounds
    )

    task_names: List[str] = []

    seen = set()

    for round_ in rounds:

        for name in round_.tasks:

            if name not in seen:
                seen.add(name)
                task_names.append(name)

    # Collect per-task metrics from original summaries.
    durations: Dict[
        str,
        List[float],
    ] = {
        name: []
        for name in task_names
    }

    tokens: Dict[
        str,
        List[float],
    ] = {
        name: []
        for name in task_names
    }

    steps: Dict[
        str,
        List[float],
    ] = {
        name: []
        for name in task_names
    }

    for summary in summaries:

        tasks = summary.get("tasks")

        if not isinstance(
            tasks,
            list,
        ):
            continue

        for task in tasks:

            if not isinstance(
                task,
                dict,
            ):
                continue

            name = task.get("name")

            if (
                not isinstance(
                    name,
                    str,
                )
                or name not in durations
            ):
                continue

            duration = task.get(
                "duration_sec"
            )

            if isinstance(
                duration,
                (int, float),
            ):
                durations[name].append(
                    float(duration)
                )

            usage = task.get("usage")

            if isinstance(
                usage,
                dict,
            ):
                total = usage.get(
                    "total_tokens"
                )

                if isinstance(
                    total,
                    int,
                ):
                    tokens[name].append(
                        float(total)
                    )

            model_steps = task.get(
                "model_steps"
            )

            if isinstance(
                model_steps,
                int,
            ):
                steps[name].append(
                    float(model_steps)
                )

    task_stats: List[
        TaskVarianceStats
    ] = []

    unstable: List[str] = []

    for name in task_names:

        outcomes = [
            round_.tasks[name]
            for round_ in rounds
            if name in round_.tasks
        ]

        successes = sum(
            1
            for outcome in outcomes
            if outcome
        )

        attempts = len(outcomes)

        rate = (
            successes / attempts
            if attempts
            else 0.0
        )

        if (
            attempts >= 2
            and successes
            not in {
                0,
                attempts,
            }
        ):
            unstable.append(name)

        task_stats.append(
            TaskVarianceStats(
                name=name,
                successes=successes,
                attempts=attempts,
                success_rate=rate,
                mean_duration_sec=(
                    statistics.mean(
                        durations[name]
                    )
                    if durations[name]
                    else 0.0
                ),
                mean_total_tokens=(
                    statistics.mean(
                        tokens[name]
                    )
                    if tokens[name]
                    else 0.0
                ),
                mean_model_steps=(
                    statistics.mean(
                        steps[name]
                    )
                    if steps[name]
                    else 0.0
                ),
            )
        )

    return MultiRoundReport(
        rounds=rounds,
        mean_resolved_rate=float(
            mean_rate
        ),
        stdev_resolved_rate=(
            float(stdev_rate)
            if stdev_rate is not None
            else None
        ),
        mean_total_tokens=float(
            mean_tokens
        ),
        mean_duration_sec=float(
            mean_duration
        ),
        task_stats=task_stats,
        unstable_tasks=unstable,
    )


def discover_v5_style_rounds(
    version_dir: Path,
) -> List[Path]:
    """
    Discover sealed Pass@1 + variance summaries under a version dir.

    Layout expected:
      version_dir/benchmark-summary.json
      version_dir/variance/runs/*/benchmark-summary.json
    """

    version_dir = Path(
        version_dir
    )

    paths: List[Path] = []

    sealed = (
        version_dir
        / "benchmark-summary.json"
    )

    if sealed.is_file():
        paths.append(sealed)

    variance_runs = (
        version_dir
        / "variance"
        / "runs"
    )

    if variance_runs.is_dir():

        for path in sorted(
            variance_runs.glob(
                "*/benchmark-summary.json"
            )
        ):
            paths.append(path)

    else:

        variance_root = (
            version_dir
            / "variance"
        )

        if variance_root.is_dir():

            for path in sorted(
                variance_root.glob(
                    "benchmark-summary*.json"
                )
            ):
                paths.append(path)

    return paths


def build_multi_round_report_from_dir(
    version_dir: Path,
) -> MultiRoundReport:

    paths = discover_v5_style_rounds(
        version_dir
    )

    if not paths:
        raise ValueError(
            "No benchmark summaries found under {}".format(
                version_dir
            )
        )

    summaries = [
        load_summary(path)
        for path in paths
    ]

    labels: List[str] = []

    for index, path in enumerate(
        paths
    ):

        if index == 0:
            labels.append("pass_at_1")
        else:
            labels.append(
                "variance-{}".format(
                    index
                )
            )

    return aggregate_suite_rounds(
        summaries,
        paths=paths,
        labels=labels,
    )


def format_multi_round_report(
    report: MultiRoundReport,
    *,
    cost_summary: Optional[
        Dict[str, Any]
    ] = None,
) -> str:
    """Render a human-readable multi-round variance + cost report."""

    lines: List[str] = [
        "Multi-round suite report",
        "",
        "Rounds:",
    ]

    for round_ in report.rounds:

        lines.append(
            "  - {}: {}/{} ({:.0%})  tokens={}  "
            "duration={:.1f}s  mode={}".format(
                round_.label,
                round_.resolved_count,
                round_.task_count,
                round_.resolved_rate,
                round_.total_tokens,
                round_.total_duration_sec,
                round_.mode,
            )
        )

    lines.append("")

    if (
        report.stdev_resolved_rate
        is None
    ):

        lines.append(
            "Mean resolved rate: {:.1%} "
            "(single round; stdev n/a)".format(
                report.mean_resolved_rate
            )
        )

    else:

        lines.append(
            "Mean resolved rate: {:.1%} ± {:.1%} "
            "(sample stdev across {} rounds)".format(
                report.mean_resolved_rate,
                report.stdev_resolved_rate,
                len(report.rounds),
            )
        )

    lines.append(
        "Mean suite tokens: {:.0f}".format(
            report.mean_total_tokens
        )
    )

    lines.append(
        "Mean suite duration: {:.1f}s".format(
            report.mean_duration_sec
        )
    )

    lines.append("")
    lines.append("Per-task stability:")

    for task in report.task_stats:

        mark = ""

        if task.name in (
            report.unstable_tasks
        ):
            mark = "  [unstable]"

        lines.append(
            "  {:28} {}/{} ({:.0%})  "
            "mean_steps={:.1f}  mean_tokens={:.0f}{}".format(
                task.name,
                task.successes,
                task.attempts,
                task.success_rate,
                task.mean_model_steps,
                task.mean_total_tokens,
                mark,
            )
        )

    if report.unstable_tasks:

        lines.append("")
        lines.append(
            "Unstable tasks: {}".format(
                ", ".join(
                    report.unstable_tasks
                )
            )
        )

    if cost_summary is not None:

        rows = cost_rows_from_summary(
            cost_summary
        )

        lines.append("")
        lines.append(
            format_cost_table(
                rows,
                title=(
                    "Cost table "
                    "(primary / sealed round)"
                ),
            )
        )

        total = summarize_cost_rows(
            rows
        )

        lines.append("")
        lines.append(
            "Primary-round total: "
            "{:.1f}s · {} tokens · {} steps · "
            "{} tool calls".format(
                total.duration_sec,
                total.total_tokens,
                total.model_steps,
                total.tool_calls,
            )
        )

    return "\n".join(lines)


def multi_round_report_to_dict(
    report: MultiRoundReport,
) -> Dict[str, Any]:

    return asdict(report)


def save_multi_round_report(
    report: MultiRoundReport,
    path: Path,
) -> None:

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            multi_round_report_to_dict(
                report
            ),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
