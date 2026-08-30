from __future__ import annotations

import argparse
import sys

from dataclasses import replace
from pathlib import Path

from minicoder.agent import (
    MiniCoderAgent,
)

from minicoder.config import (
    AgentConfig,
    DeepSeekConfig,
)

from minicoder.model.client import (
    DeepSeekClient,
    ModelError,
)

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.registry import (
    create_default_registry,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Run MiniCoder on a programming task."
        )
    )

    parser.add_argument(
        "workspace",
        help=(
            "Repository directory MiniCoder "
            "is allowed to modify."
        ),
    )

    parser.add_argument(
        "task",
        help=(
            "Natural-language programming task."
        ),
    )

    parser.add_argument(
        "--model",
        default=None,
        help=(
            "Override the DeepSeek model. "
            "Example: deepseek-v4-pro"
        ),
    )

    parser.add_argument(
        "--max-steps",
        type=int,
        default=20,
        help=(
            "Maximum number of model rounds."
        ),
    )

    parser.add_argument(
        "--trace-json",
        default=None,
        help=(
            "Optional path for saving a "
            "structured execution trace."
        ),
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.max_steps <= 0:
        print(
            "Error: --max-steps must be positive.",
            file=sys.stderr,
        )

        return 2

    try:
        workspace = Workspace(
            Path(args.workspace)
        )

    except ToolError as exc:

        print(
            "Workspace error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    agent_config = AgentConfig(
        max_steps=args.max_steps,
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
            "Model configuration error: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 2

    registry = (
        create_default_registry(
            workspace,
            command_timeout_sec=(
                agent_config
                .command_timeout_sec
            ),
            max_command_output_chars=(
                agent_config
                .max_tool_output_chars
            ),
        )
    )

    def print_event(
        message: str,
    ) -> None:
        print(
            message,
            flush=True,
        )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=agent_config,
        on_event=print_event,
    )

    print(
        "MiniCoder started",
        flush=True,
    )

    print(
        "Workspace: {}".format(
            workspace.root
        ),
        flush=True,
    )

    print(
        "Model: {}".format(
            deepseek_config.model
        ),
        flush=True,
    )

    print()

    result = agent.run(
        args.task
    )

    print()
    print(
        "MiniCoder finished"
    )

    print(
        "Termination: {}".format(
            result.termination_reason
        )
    )

    print(
        "Model steps: {}".format(
            result.steps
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
        "Repository changed: {}".format(
            "yes"
            if result.repo_changed
            else "no"
        )
    )

    print(
        "Validation attempted: {}".format(
            "yes"
            if result.validation_attempted
            else "no"
        )
    )

    print(
        "Current changes validated: {}".format(
            "yes"
            if result.validation_passed
            else "no"
        )
    )

    if result.usage:

        total_tokens = (
            result.usage.get(
                "total_tokens"
            )
        )

        if total_tokens is not None:

            print(
                "API tokens: {}".format(
                    total_tokens
                )
            )

    print()
    print(
        "Final answer:"
    )

    print(
        result.final_answer
    )

    if (
        args.trace_json
        and result.trace
        is not None
    ):

        result.trace.save_json(
            Path(
                args.trace_json
            )
        )

        print(
            "Trace saved: {}".format(
                args.trace_json
            )
        )

    return (
        0
        if result.completed
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )