from __future__ import annotations

import argparse
import sys

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from minicoder.benchmark import (
    BenchmarkRunner,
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


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Run a MiniCoder controlled benchmark."
        )
    )

    parser.add_argument(
        "manifest",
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
                args.manifest
            ),
            split=args.split,
            output_dir=output_dir,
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

    print(
        "Resolved: {}/{} ({:.1%})".format(
            summary.resolved_count,
            summary.task_count,
            summary.resolved_rate,
        )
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

    print(
        "Results: {}".format(
            output_dir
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