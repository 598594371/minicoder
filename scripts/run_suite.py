from __future__ import annotations

import argparse
import os
import subprocess
import sys

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Optional

from minicoder.benchmark import (
    BenchmarkRunner,
    load_suite_spec,
)

from minicoder.config import (
    AgentConfig,
    DeepSeekConfig,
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


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Run a MiniCoder benchmark suite."
        )
    )

    parser.add_argument(
        "suite",
        help=(
            "Path to suite JSON."
        ),
    )

    parser.add_argument(
        "--model",
        default=None,
    )

    parser.add_argument(
        "--split",
        choices=[
            "all",
            "dev",
            "heldout",
        ],
        default="dev",
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
    )

    parser.add_argument(
        "--max-steps",
        type=int,
        default=40,
    )

    parser.add_argument(
        "--output-dir",
        default=None,
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.repeats <= 0:
        print(
            "Error: --repeats must be positive.",
            file=sys.stderr,
        )

        return 2

    if args.max_steps <= 0:
        print(
            "Error: --max-steps must be positive.",
            file=sys.stderr,
        )

        return 2

    project_root = (
        Path.cwd().resolve()
    )

    load_project_env(
        project_root
    )

    try:
        suite = load_suite_spec(
            Path(args.suite),
            project_root,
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

    config = (
        DeepSeekConfig.from_env()
    )

    if args.model is not None:

        config = replace(
            config,
            model=args.model,
        )

    try:
        model = DeepSeekClient(
            config
        )

    except ModelError as exc:

        print(
            "Model error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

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
            / "suites"
            / suite.name
            / timestamp
        )

    commit = current_git_commit(
        project_root
    )

    runner = BenchmarkRunner(
        model=model,
        project_root=project_root,
        agent_config=AgentConfig(
            max_steps=(
                args.max_steps
            )
        ),
        metadata={
            "model": config.model,
            "max_steps": (
                args.max_steps
            ),
            "agent_commit": (
                commit
                if commit
                is not None
                else "unknown"
            ),
        },
        on_event=lambda message: print(
            message,
            flush=True,
        ),
    )

    try:

        summary = runner.run(
            suite=suite,
            output_dir=output_dir,
            split=args.split,
            repeats=args.repeats,
        )

    except Exception as exc:

        print(
            "Benchmark error: {}".format(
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
        "Suite: {}".format(
            summary["suite"]
        )
    )

    print(
        "Split: {}".format(
            summary["split"]
        )
    )

    print(
        "Runs: {}".format(
            summary["total_runs"]
        )
    )

    print(
        "Resolved: {}/{}".format(
            summary["resolved_runs"],
            summary["total_runs"],
        )
    )

    print(
        "Resolved rate: {:.1%}".format(
            summary["resolved_rate"]
        )
    )

    print(
        "Mean model steps: {}".format(
            summary[
                "mean_model_steps"
            ]
        )
    )

    print(
        "Mean tool calls: {}".format(
            summary[
                "mean_tool_calls"
            ]
        )
    )

    print(
        "Run errors: {}".format(
            summary[
                "run_errors"
            ]
        )
    )

    print(
        "Results: {}".format(
            output_dir
        )
    )

    # Unresolved coding tasks are benchmark outcomes,
    # not failures of the benchmark program itself.
    return (
        1
        if summary["run_errors"]
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
