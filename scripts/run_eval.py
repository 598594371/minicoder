from __future__ import annotations

import argparse
import sys

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from minicoder.config import (
    AgentConfig,
    DeepSeekConfig,
)

from minicoder.evaluation import (
    EvaluationRunner,
    load_eval_spec,
)

from minicoder.model.client import (
    DeepSeekClient,
    ModelError,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Run an isolated MiniCoder evaluation."
        )
    )

    parser.add_argument(
        "spec",
        help=(
            "Path to the evaluation JSON spec."
        ),
    )

    parser.add_argument(
        "--model",
        default=None,
        help=(
            "Override the configured model."
        ),
    )

    parser.add_argument(
        "--max-steps",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Optional result directory."
        ),
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    project_root = (
        Path.cwd().resolve()
    )

    try:
        spec = load_eval_spec(
            Path(args.spec),
            project_root,
        )

    except (
        OSError,
        ValueError,
    ) as exc:

        print(
            "Evaluation spec error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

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

    agent_config = AgentConfig(
        max_steps=args.max_steps,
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
            / "{}-{}".format(
                spec.name,
                timestamp,
            )
        )

    def print_event(
        message: str,
    ) -> None:
        print(
            message,
            flush=True,
        )

    runner = EvaluationRunner(
        model=model,
        agent_config=(
            agent_config
        ),
        on_event=print_event,
    )

    try:

        result = runner.run(
            spec,
            output_dir,
        )

    except Exception as exc:

        print(
            "Evaluation failed: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    print()
    print(
        "Evaluation finished"
    )

    print(
        "Task: {}".format(
            result.name
        )
    )

    print(
        "Agent completed: {}".format(
            result.agent_completed
        )
    )

    print(
        "Termination: {}".format(
            result.termination_reason
        )
    )

    print(
        "Model steps: {}".format(
            result.model_steps
        )
    )

    print(
        "Tool calls: {}".format(
            result.tool_calls
        )
    )

    print(
        "Tool failures: {}".format(
            result.tool_failures
        )
    )

    print(
        "Actual repo changed: {}".format(
            result.actual_repo_changed
        )
    )

    print(
        "Changed files: {}".format(
            len(
                result.changed_files
            )
        )
    )

    print(
        "Current revision validated: {}".format(
            result.validation_passed
        )
    )

    print(
        "Visible tests: {}".format(
            "PASS"
            if result.visible_passed
            else "FAIL"
        )
    )

    print(
        "Acceptance: {}".format(
            "PASS"
            if result.acceptance_passed
            else "FAIL"
        )
    )

    print(
        "Resolved: {}".format(
            result.resolved
        )
    )

    print(
        "Clean completion: {}".format(
            result.clean_completion
        )
    )

    print(
        "Results: {}".format(
            output_dir
        )
    )

    return (
        0
        if result.resolved
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )