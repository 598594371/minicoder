from __future__ import annotations

import argparse
import os
import sys

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from minicoder.benchmark import (
    DEV_MAX_REPEATS,
    BenchmarkRunner,
    assert_heldout_ready,
    assert_heldout_variance_ready,
    assert_repeat_policy,
    current_git_commit,
    heldout_version_dir,
    load_benchmark_manifest,
)

from minicoder.config import (
    AgentConfig,
    DeepSeekConfig,
)

from minicoder.evaluation import (
    EvaluationRunner,
)

from minicoder.model.client import (
    DeepSeekClient,
    ModelError,
)


def load_project_env(
    project_root: Path,
) -> None:

    env_path = (
        project_root
        / ".env"
    )

    if not env_path.is_file():
        return

    for line in env_path.read_text(
        encoding="utf-8"
    ).splitlines():

        line = line.strip()

        if (
            not line
            or line.startswith("#")
            or "=" not in line
        ):
            continue

        key, value = line.split(
            "=",
            1,
        )

        key = key.strip()

        value = (
            value.strip()
            .strip('"')
            .strip("'")
        )

        if (
            key
            and key not in os.environ
        ):
            os.environ[key] = value

    if (
        not os.environ.get(
            "DEEPSEEK_API_KEY"
        )
        and os.environ.get(
            "OPENAI_API_KEY"
        )
    ):
        os.environ[
            "DEEPSEEK_API_KEY"
        ] = os.environ[
            "OPENAI_API_KEY"
        ]

    if (
        not os.environ.get(
            "DEEPSEEK_BASE_URL"
        )
        and os.environ.get(
            "OPENAI_BASE_URL"
        )
    ):
        os.environ[
            "DEEPSEEK_BASE_URL"
        ] = os.environ[
            "OPENAI_BASE_URL"
        ]

    if (
        not os.environ.get(
            "DEEPSEEK_MODEL"
        )
        and os.environ.get(
            "OPENAI_MODEL"
        )
    ):
        os.environ[
            "DEEPSEEK_MODEL"
        ] = os.environ[
            "OPENAI_MODEL"
        ]


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Run a MiniCoder benchmark suite. "
            "Dev: ≤{} repeats/task. "
            "Held-out: Pass@1 (1 run/task); optional "
            "full-suite --mode variance.".format(
                DEV_MAX_REPEATS
            )
        )
    )

    parser.add_argument(
        "suite",
    )

    parser.add_argument(
        "--split",
        choices=[
            "dev",
            "heldout",
        ],
        default="dev",
    )

    parser.add_argument(
        "--mode",
        choices=[
            "pass_at_1",
            "variance",
        ],
        default="pass_at_1",
        help=(
            "held-out only: sealed Pass@1, or a second "
            "full-suite variance round (agent unchanged)."
        ),
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
        help=(
            "Dev: 1–{} runs per task. "
            "Held-out: must stay 1.".format(
                DEV_MAX_REPEATS
            )
        ),
    )

    parser.add_argument(
        "--model",
        default=None,
    )

    parser.add_argument(
        "--max-steps",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--output-dir",
        default=None,
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    project_root = (
        Path.cwd().resolve()
    )

    load_project_env(
        project_root
    )

    try:
        manifest = (
            load_benchmark_manifest(
                Path(
                    args.suite
                )
            )
        )

    except (
        OSError,
        ValueError,
    ) as exc:

        print(
            "Suite error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    try:

        assert_repeat_policy(
            split=args.split,
            repeats=args.repeats,
            mode=args.mode,
        )

    except ValueError as exc:

        print(
            "Repeat policy error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    agent_commit = None

    if args.split == "heldout":

        if args.mode == "variance":

            print(
                "HELD-OUT VARIANCE: "
                "full suite again; agent unchanged; "
                "does not overwrite sealed Pass@1; "
                "no cherry-picking of task failures.",
                flush=True,
            )

            try:
                agent_commit = (
                    assert_heldout_variance_ready(
                        project_root,
                        manifest,
                    )
                )

            except ValueError as exc:

                print(
                    "Held-out variance check failed: {}".format(
                        exc
                    ),
                    file=sys.stderr,
                )

                return 2

        else:

            print(
                "HELD-OUT PROTOCOL: "
                "tasks + agent frozen; "
                "record commit; Pass@1 only "
                "(1 run/task); "
                "do not retarget agent at these results.",
                flush=True,
            )

            try:
                agent_commit = (
                    assert_heldout_ready(
                        project_root,
                        manifest,
                    )
                )

            except ValueError as exc:

                print(
                    "Held-out freeze check failed: {}".format(
                        exc
                    ),
                    file=sys.stderr,
                )

                return 2

        print(
            "Frozen agent commit: {}".format(
                agent_commit
            ),
            flush=True,
        )

        print(
            "Experiment version: V{}".format(
                manifest["version"]
            ),
            flush=True,
        )

    else:

        print(
            "DEV PROTOCOL: "
            "iteration OK; analyzing ≤{} "
            "repeat run(s) per task.".format(
                args.repeats
            ),
            flush=True,
        )

        agent_commit = (
            current_git_commit(
                project_root
            )
        )

    deepseek_config = (
        DeepSeekConfig.from_env()
    )

    if args.model is not None:

        deepseek_config = replace(
            deepseek_config,
            model=args.model,
        )

    try:

        model = DeepSeekClient(
            deepseek_config
        )

    except ModelError as exc:

        print(
            "Model error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    evaluation_runner = (
        EvaluationRunner(
            model=model,
            agent_config=AgentConfig(
                max_steps=(
                    args.max_steps
                )
            ),
            on_event=lambda message: print(
                message,
                flush=True,
            ),
        )
    )

    runner = BenchmarkRunner(
        evaluation_runner=(
            evaluation_runner
        ),
        project_root=(
            project_root
        ),
    )

    if args.output_dir:

        output_dir = Path(
            args.output_dir
        )

    elif args.split == "heldout":

        timestamp = (
            datetime.utcnow()
            .strftime(
                "%Y%m%d-%H%M%S"
            )
        )

        version_dir = (
            heldout_version_dir(
                project_root,
                str(
                    manifest[
                        "name"
                    ]
                ),
                int(
                    manifest[
                        "version"
                    ]
                ),
            )
        )

        if args.mode == "variance":

            output_dir = (
                version_dir
                / "variance"
                / "runs"
                / timestamp
            )

        else:

            output_dir = (
                version_dir
                / "runs"
                / timestamp
            )

    else:

        timestamp = (
            datetime.utcnow()
            .strftime(
                "%Y%m%d-%H%M%S"
            )
        )

        output_dir = (
            project_root
            / "results"
            / "benchmark-{}-{}".format(
                args.split,
                timestamp,
            )
        )

    try:

        summary = runner.run(
            manifest_path=Path(
                args.suite
            ),
            split=args.split,
            output_dir=output_dir,
            agent_commit=(
                agent_commit
            ),
            repeats=args.repeats,
            mode=args.mode,
        )

    except Exception as exc:

        print(
            "Benchmark failed: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    print()
    print(
        "Benchmark finished"
    )

    print(
        "Benchmark: {}".format(
            summary.benchmark_name
        )
    )

    print(
        "Split: {}".format(
            summary.split
        )
    )

    if (
        summary.experiment_version
        is not None
    ):

        print(
            "Version: V{}".format(
                summary.experiment_version
            )
        )

    if (
        summary.agent_commit
        is not None
    ):

        print(
            "Agent commit: {}".format(
                summary.agent_commit
            )
        )

    print(
        "Resolved: {}/{} ({:.1%})".format(
            summary.resolved_count,
            summary.task_count,
            summary.resolved_rate,
        )
    )

    if (
        summary.pass_at_1
        is not None
    ):

        print(
            "Pass@1: {:.1%}".format(
                summary.pass_at_1
            )
        )

    print(
        "Mode: {} | Repeats/task: {}".format(
            summary.mode,
            summary.repeats,
        )
    )

    if summary.sealed:

        print(
            "SEALED: keep V{}: {}/{}. "
            "Do not retarget the agent at these "
            "held-out tasks. Optional variance: "
            "--mode variance (full suite, same agent). "
            "Upgrade → bump version and re-run Pass@1.".format(
                summary.experiment_version,
                summary.resolved_count,
                summary.task_count,
            )
        )

    elif (
        args.split == "heldout"
        and args.mode == "variance"
    ):

        print(
            "VARIANCE ROUND: reported separately; "
            "sealed Pass@1 unchanged. "
            "Do not cherry-pick failed tasks."
        )

    print(
        "Clean completion: "
        "{}/{} ({:.1%})".format(
            summary.clean_completion_count,
            summary.task_count,
            summary.clean_completion_rate,
        )
    )

    print(
        "Mean model steps: {:.2f}".format(
            summary.mean_model_steps
        )
    )

    print(
        "Mean tool calls: {:.2f}".format(
            summary.mean_tool_calls
        )
    )

    print(
        "Mean tool failures: {:.2f}".format(
            summary.mean_tool_failures
        )
    )

    from minicoder.cost import (
        CostRow,
        format_cost_table,
        usage_tokens,
    )

    print()
    print(
        format_cost_table(
            [
                CostRow(
                    label=task.name,
                    duration_sec=(
                        task.duration_sec
                    ),
                    model_steps=(
                        task.model_steps
                    ),
                    tool_calls=(
                        task.tool_calls
                    ),
                    prompt_tokens=usage_tokens(
                        task.usage
                    )[
                        "prompt_tokens"
                    ],
                    completion_tokens=usage_tokens(
                        task.usage
                    )[
                        "completion_tokens"
                    ],
                    total_tokens=usage_tokens(
                        task.usage
                    )[
                        "total_tokens"
                    ],
                    resolved=(
                        task.resolved
                    ),
                )
                for task in summary.tasks
            ],
            title="Cost table",
        )
    )

    print(
        "Results: {}".format(
            output_dir
        )
    )

    print()
    print("Per-task outcomes:")
    failure_counts = {}
    for task in summary.tasks:
        mark = "PASS" if task.resolved else "FAIL"
        print(
            "  {:28} {}  class={}  term={}  steps={}".format(
                task.name,
                mark,
                task.failure_class,
                task.termination_reason,
                task.model_steps,
            )
        )
        failure_counts[task.failure_class] = (
            failure_counts.get(task.failure_class, 0)
            + 1
        )

    if failure_counts:
        print(
            "Failure-class counts: {}".format(
                ", ".join(
                    "{}={}".format(key, value)
                    for key, value in sorted(
                        failure_counts.items()
                    )
                )
            )
        )

    return (
        0
        if (
            summary.resolved_count
            == summary.task_count
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
