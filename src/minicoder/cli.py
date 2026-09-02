from __future__ import annotations

import argparse
import json
import os
import sys

from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from minicoder.ablation import (
    ABLATION_VARIANTS,
    build_ablation_variant,
    list_ablation_variants,
)

from minicoder.agent import (
    MiniCoderAgent,
)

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

from minicoder.cost import (
    CostRow,
    format_cost_table,
    usage_tokens,
)

from minicoder.evaluation import (
    EvaluationRunner,
    load_eval_spec,
)

from minicoder.model.client import (
    DeepSeekClient,
    ModelError,
)

from minicoder.reporting import (
    build_multi_round_report_from_dir,
    format_multi_round_report,
    load_summary,
    save_multi_round_report,
)

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.registry import (
    create_default_registry,
)


DEMO_TASK = (
    "The function tinyutils.mean currently returns 0.0 for "
    "an empty list, which is correct, but it raises TypeError "
    "on non-numeric values. Keep empty-list behavior. Make mean "
    "raise ValueError with a clear message when any element is "
    "not an int or float (bools are not allowed). Update or add "
    "tests under tests/ so the new behavior is covered, then "
    "run the tests."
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


def _build_model(
    model_name: Optional[str],
) -> tuple:

    deepseek_config = (
        DeepSeekConfig.from_env()
    )

    if model_name is not None:

        deepseek_config = replace(
            deepseek_config,
            model=model_name,
        )

    model = DeepSeekClient(
        deepseek_config
    )

    return model, deepseek_config


def cmd_fix(
    args: argparse.Namespace,
) -> int:

    project_root = Path.cwd().resolve()

    load_project_env(
        project_root
    )

    if args.max_steps <= 0:
        print(
            "Error: --max-steps must be positive.",
            file=sys.stderr,
        )
        return 2

    workspace_path = Path(
        args.workspace
    )

    if args.demo:

        workspace_path = (
            project_root
            / "eval"
            / "demo_repo"
        )

        task = DEMO_TASK

        if args.task:
            task = args.task

    else:

        if not args.task:
            print(
                "Error: provide a task string, "
                "or use --demo.",
                file=sys.stderr,
            )
            return 2

        task = args.task

    try:
        workspace = Workspace(
            workspace_path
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

    try:
        model, deepseek_config = (
            _build_model(
                args.model
            )
        )

    except ModelError as exc:

        print(
            "Model configuration error: {}".format(
                exc
            ),
            file=sys.stderr,
        )
        return 2

    registry = create_default_registry(
        workspace,
        command_timeout_sec=(
            agent_config.command_timeout_sec
        ),
        max_command_output_chars=(
            agent_config.max_tool_output_chars
        ),
        include_apply_patch=(
            not args.no_apply_patch
        ),
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=agent_config,
        on_event=lambda message: print(
            message,
            flush=True,
        ),
    )

    print("MiniCoder fix", flush=True)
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
    print(flush=True)

    result = agent.run(task)

    tokens = usage_tokens(
        result.usage
    )

    cost = CostRow(
        label="run",
        duration_sec=0.0,
        model_steps=result.steps,
        tool_calls=result.tool_calls,
        prompt_tokens=tokens[
            "prompt_tokens"
        ],
        completion_tokens=tokens[
            "completion_tokens"
        ],
        total_tokens=tokens[
            "total_tokens"
        ],
        resolved=result.completed,
    )

    print()
    print("MiniCoder finished")
    print(
        "Termination: {}".format(
            result.termination_reason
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
        "Validation passed: {}".format(
            "yes"
            if result.validation_passed
            else "no"
        )
    )
    print()
    print(
        format_cost_table(
            [cost],
            include_total=False,
            title="Cost",
        )
    )
    print()
    print("Final answer:")
    print(result.final_answer)

    if (
        args.trace_json
        and result.trace is not None
    ):

        result.trace.save_json(
            Path(args.trace_json)
        )
        print(
            "Trace saved: {}".format(
                args.trace_json
            )
        )

    return 0 if result.completed else 1


def cmd_report(
    args: argparse.Namespace,
) -> int:

    version_dir = Path(
        args.version_dir
    )

    try:
        report = (
            build_multi_round_report_from_dir(
                version_dir
            )
        )

    except (
        OSError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:

        print(
            "Report error: {}".format(
                exc
            ),
            file=sys.stderr,
        )
        return 2

    sealed = (
        version_dir
        / "benchmark-summary.json"
    )

    cost_summary = None

    if sealed.is_file():
        cost_summary = load_summary(
            sealed
        )

    text = format_multi_round_report(
        report,
        cost_summary=cost_summary,
    )

    print(text)

    if args.output:

        output = Path(args.output)

        save_multi_round_report(
            report,
            output,
        )

        print()
        print(
            "JSON saved: {}".format(
                output
            )
        )

    return 0


def cmd_ablation(
    args: argparse.Namespace,
) -> int:

    project_root = Path.cwd().resolve()

    load_project_env(
        project_root
    )

    if args.split != "dev":
        print(
            "Ablation is Dev-only. "
            "Do not ablate against sealed held-out.",
            file=sys.stderr,
        )
        return 2

    try:
        manifest = (
            load_benchmark_manifest(
                Path(args.suite)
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

    if args.variant == "all":
        variants = list_ablation_variants(
            max_steps=args.max_steps,
        )
    else:
        variants = [
            build_ablation_variant(
                args.variant,
                max_steps=args.max_steps,
            )
        ]

    task_paths: List[str] = list(
        manifest[
            "development_tasks"
        ]
    )

    if args.task_limit is not None:

        if args.task_limit <= 0:
            print(
                "Error: --task-limit must be positive.",
                file=sys.stderr,
            )
            return 2

        task_paths = task_paths[
            : args.task_limit
        ]

    timestamp = (
        datetime.utcnow().strftime(
            "%Y%m%d-%H%M%S"
        )
    )

    if args.output_dir:
        root_output = Path(
            args.output_dir
        )
    else:
        root_output = (
            project_root
            / "results"
            / "ablation-{}".format(
                timestamp
            )
        )

    root_output.mkdir(
        parents=True,
        exist_ok=True,
    )

    agent_commit = current_git_commit(
        project_root
    )

    overall = {
        "suite": str(
            Path(args.suite)
        ),
        "split": "dev",
        "agent_commit": agent_commit,
        "max_steps": args.max_steps,
        "variants": [],
    }

    print(
        "ABLATION (dev): proving harness "
        "modules matter. Variants: {}".format(
            ", ".join(
                variant.name
                for variant in variants
            )
        ),
        flush=True,
    )

    for variant in variants:

        print()
        print(
            "=== Ablation: {} ===".format(
                variant.name
            ),
            flush=True,
        )
        print(
            variant.description,
            flush=True,
        )

        try:
            model, deepseek_config = (
                _build_model(
                    args.model
                )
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
                agent_config=(
                    variant.agent_config
                ),
                include_apply_patch=(
                    variant.include_apply_patch
                ),
                on_event=lambda message: print(
                    message,
                    flush=True,
                ),
            )
        )

        variant_dir = (
            root_output
            / variant.name
        )

        variant_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        task_results = []

        for index, task_path in enumerate(
            task_paths,
            start=1,
        ):

            spec = load_eval_spec(
                project_root
                / task_path,
                project_root,
            )

            task_dir = (
                variant_dir
                / "{:02d}-{}".format(
                    index,
                    spec.name,
                )
            )

            print(
                "Task {}/{}: {}".format(
                    index,
                    len(task_paths),
                    spec.name,
                ),
                flush=True,
            )

            result = (
                evaluation_runner.run(
                    spec,
                    task_dir,
                )
            )

            resolved = (
                result.valid_benchmark_setup
                and result.resolved
            )

            task_results.append(
                {
                    "name": spec.name,
                    "category": (
                        spec.category
                    ),
                    "resolved": resolved,
                    "termination_reason": (
                        result.termination_reason
                    ),
                    "failure_class": (
                        result.failure_class
                    ),
                    "model_steps": (
                        result.model_steps
                    ),
                    "tool_calls": (
                        result.tool_calls
                    ),
                    "tool_failures": (
                        result.tool_failures
                    ),
                    "duration_sec": (
                        result.duration_sec
                    ),
                    "usage": dict(
                        result.usage
                    ),
                    "agent_completed": (
                        result.agent_completed
                    ),
                    "validation_passed": (
                        result.validation_passed
                    ),
                    "visible_passed": (
                        result.visible_passed
                    ),
                    "acceptance_passed": (
                        result.acceptance_passed
                    ),
                }
            )

        resolved_count = sum(
            1
            for item in task_results
            if item["resolved"]
        )

        summary = {
            "variant": variant.name,
            "description": (
                variant.description
            ),
            "include_apply_patch": (
                variant.include_apply_patch
            ),
            "agent_config": asdict(
                variant.agent_config
            ),
            "model": (
                deepseek_config.model
            ),
            "task_count": len(
                task_results
            ),
            "resolved_count": (
                resolved_count
            ),
            "resolved_rate": (
                resolved_count
                / len(task_results)
                if task_results
                else 0.0
            ),
            "tasks": task_results,
        }

        (
            variant_dir
            / "ablation-summary.json"
        ).write_text(
            json.dumps(
                summary,
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        print(
            format_cost_table(
                [
                    CostRow(
                        label=item[
                            "name"
                        ],
                        duration_sec=item[
                            "duration_sec"
                        ],
                        model_steps=item[
                            "model_steps"
                        ],
                        tool_calls=item[
                            "tool_calls"
                        ],
                        prompt_tokens=usage_tokens(
                            item[
                                "usage"
                            ]
                        )[
                            "prompt_tokens"
                        ],
                        completion_tokens=usage_tokens(
                            item[
                                "usage"
                            ]
                        )[
                            "completion_tokens"
                        ],
                        total_tokens=usage_tokens(
                            item[
                                "usage"
                            ]
                        )[
                            "total_tokens"
                        ],
                        resolved=item[
                            "resolved"
                        ],
                    )
                    for item in task_results
                ],
                title=(
                    "Cost · {}".format(
                        variant.name
                    )
                ),
            )
        )

        print(
            "Resolved: {}/{} ({:.1%})".format(
                resolved_count,
                len(task_results),
                summary[
                    "resolved_rate"
                ],
            ),
            flush=True,
        )

        overall["variants"].append(
            {
                "name": variant.name,
                "resolved": "{}/{}".format(
                    resolved_count,
                    len(task_results),
                ),
                "resolved_rate": summary[
                    "resolved_rate"
                ],
                "output_dir": str(
                    variant_dir
                ),
            }
        )

    (
        root_output
        / "ablation-overview.json"
    ).write_text(
        json.dumps(
            overall,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print()
    print("Ablation finished")
    print(
        "Results: {}".format(
            root_output
        )
    )

    for item in overall["variants"]:
        print(
            "  {}: {} ({:.1%})".format(
                item["name"],
                item["resolved"],
                item["resolved_rate"],
            )
        )

    return 0


def cmd_suite(
    args: argparse.Namespace,
) -> int:

    project_root = Path.cwd().resolve()

    load_project_env(
        project_root
    )

    try:
        manifest = (
            load_benchmark_manifest(
                Path(args.suite)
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
                "does not overwrite sealed Pass@1.",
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
                "tasks + agent frozen; Pass@1 only.",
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

    else:

        print(
            "DEV PROTOCOL: iteration OK; "
            "≤{} repeats/task.".format(
                args.repeats
            ),
            flush=True,
        )

        agent_commit = (
            current_git_commit(
                project_root
            )
        )

    try:
        model, _ = _build_model(
            args.model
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
                max_steps=args.max_steps,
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
        project_root=project_root,
    )

    if args.output_dir:
        output_dir = Path(
            args.output_dir
        )

    elif args.split == "heldout":

        timestamp = (
            datetime.utcnow().strftime(
                "%Y%m%d-%H%M%S"
            )
        )

        version_dir = (
            heldout_version_dir(
                project_root,
                str(
                    manifest["name"]
                ),
                int(
                    manifest["version"]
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
            datetime.utcnow().strftime(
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
            agent_commit=agent_commit,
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
    print("Benchmark finished")
    print(
        "Resolved: {}/{} ({:.1%})".format(
            summary.resolved_count,
            summary.task_count,
            summary.resolved_rate,
        )
    )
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

    return (
        0
        if summary.resolved_count
        == summary.task_count
        else 1
    )


def build_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(
        prog="minicoder",
        description=(
            "MiniCoder: minimal repository-level coding agent."
        ),
    )

    sub = parser.add_subparsers(
        dest="command",
        required=True,
    )

    fix = sub.add_parser(
        "fix",
        help=(
            "Run the agent on a local workspace."
        ),
    )

    fix.add_argument(
        "workspace",
        nargs="?",
        default=".",
        help=(
            "Repository directory (default: .). "
            "Ignored with --demo."
        ),
    )

    fix.add_argument(
        "task",
        nargs="?",
        default=None,
        help=(
            "Natural-language programming task."
        ),
    )

    fix.add_argument(
        "--demo",
        action="store_true",
        help=(
            "Use eval/demo_repo with a built-in task."
        ),
    )

    fix.add_argument(
        "--model",
        default=None,
    )

    fix.add_argument(
        "--max-steps",
        type=int,
        default=20,
    )

    fix.add_argument(
        "--no-apply-patch",
        action="store_true",
        help=(
            "Ablation-style: omit apply_patch tool."
        ),
    )

    fix.add_argument(
        "--trace-json",
        default=None,
    )

    fix.set_defaults(
        func=cmd_fix
    )

    report = sub.add_parser(
        "report",
        help=(
            "Aggregate Pass@1 + variance rounds "
            "and print cost / stability."
        ),
    )

    report.add_argument(
        "version_dir",
        help=(
            "Held-out version directory, e.g. "
            "results/heldout/controlled-v1/v5"
        ),
    )

    report.add_argument(
        "--output",
        default=None,
        help=(
            "Optional JSON path for the "
            "multi-round report."
        ),
    )

    report.set_defaults(
        func=cmd_report
    )

    ablation = sub.add_parser(
        "ablation",
        help=(
            "Dev-only ablation over harness modules."
        ),
    )

    ablation.add_argument(
        "suite",
        help=(
            "Suite manifest, e.g. "
            "eval/suites/controlled_v1.json"
        ),
    )

    ablation.add_argument(
        "--variant",
        choices=list(
            ABLATION_VARIANTS
        )
        + ["all"],
        default="all",
    )

    ablation.add_argument(
        "--split",
        choices=["dev"],
        default="dev",
    )

    ablation.add_argument(
        "--task-limit",
        type=int,
        default=None,
        help=(
            "Only first N dev tasks "
            "(cheaper smoke ablation)."
        ),
    )

    ablation.add_argument(
        "--model",
        default=None,
    )

    ablation.add_argument(
        "--max-steps",
        type=int,
        default=40,
    )

    ablation.add_argument(
        "--output-dir",
        default=None,
    )

    ablation.set_defaults(
        func=cmd_ablation
    )

    suite = sub.add_parser(
        "suite",
        help=(
            "Run controlled Dev / Held-out suite."
        ),
    )

    suite.add_argument(
        "suite",
    )

    suite.add_argument(
        "--split",
        choices=[
            "dev",
            "heldout",
        ],
        default="dev",
    )

    suite.add_argument(
        "--mode",
        choices=[
            "pass_at_1",
            "variance",
        ],
        default="pass_at_1",
    )

    suite.add_argument(
        "--repeats",
        type=int,
        default=1,
        help=(
            "Dev: 1–{}. Held-out: must be 1.".format(
                DEV_MAX_REPEATS
            )
        ),
    )

    suite.add_argument(
        "--model",
        default=None,
    )

    suite.add_argument(
        "--max-steps",
        type=int,
        default=30,
    )

    suite.add_argument(
        "--output-dir",
        default=None,
    )

    suite.set_defaults(
        func=cmd_suite
    )

    return parser


def main(
    argv: Optional[List[str]] = None,
) -> int:

    parser = build_parser()

    args = parser.parse_args(
        argv
    )

    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
