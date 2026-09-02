from pathlib import Path

from minicoder.ablation import (
    build_ablation_variant,
    list_ablation_variants,
)

from minicoder.cost import (
    CostRow,
    cost_rows_from_summary,
    format_cost_table,
    summarize_cost_rows,
)

from minicoder.reporting import (
    aggregate_suite_rounds,
    discover_v5_style_rounds,
    format_multi_round_report,
)

from minicoder.tools.base import (
    Workspace,
)

from minicoder.tools.registry import (
    create_default_registry,
)


def test_format_cost_table():

    table = format_cost_table(
        [
            CostRow(
                label="a",
                duration_sec=1.5,
                model_steps=3,
                tool_calls=4,
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
                resolved=True,
            ),
            CostRow(
                label="b",
                duration_sec=2.5,
                model_steps=7,
                tool_calls=8,
                prompt_tokens=20,
                completion_tokens=10,
                total_tokens=30,
                resolved=False,
            ),
        ],
        title="Cost",
    )

    assert "Cost" in table
    assert "TOTAL" in table
    assert "45" in table


def test_summarize_cost_rows():

    total = summarize_cost_rows(
        [
            CostRow(
                label="a",
                duration_sec=1.0,
                model_steps=2,
                tool_calls=3,
                prompt_tokens=4,
                completion_tokens=5,
                total_tokens=9,
            )
        ]
    )

    assert total.label == "TOTAL"
    assert total.total_tokens == 9


def test_cost_rows_from_summary():

    rows = cost_rows_from_summary(
        {
            "tasks": [
                {
                    "name": "t1",
                    "resolved": True,
                    "duration_sec": 1.0,
                    "model_steps": 2,
                    "tool_calls": 3,
                    "usage": {
                        "prompt_tokens": 4,
                        "completion_tokens": 5,
                        "total_tokens": 9,
                    },
                }
            ]
        }
    )

    assert len(rows) == 1
    assert rows[0].label == "t1"
    assert rows[0].total_tokens == 9


def test_aggregate_suite_rounds_mean_stdev():

    summaries = [
        {
            "mode": "pass_at_1",
            "resolved_count": 5,
            "task_count": 5,
            "resolved_rate": 1.0,
            "total_duration_sec": 100.0,
            "total_usage": {
                "total_tokens": 1000,
            },
            "mean_model_steps": 10.0,
            "mean_tool_calls": 12.0,
            "tasks": [
                {
                    "name": "stable",
                    "resolved": True,
                    "duration_sec": 10.0,
                    "model_steps": 5,
                    "usage": {
                        "total_tokens": 100,
                    },
                },
                {
                    "name": "flaky",
                    "resolved": True,
                    "duration_sec": 20.0,
                    "model_steps": 8,
                    "usage": {
                        "total_tokens": 200,
                    },
                },
            ],
        },
        {
            "mode": "variance",
            "resolved_count": 4,
            "task_count": 5,
            "resolved_rate": 0.8,
            "total_duration_sec": 90.0,
            "total_usage": {
                "total_tokens": 900,
            },
            "mean_model_steps": 9.0,
            "mean_tool_calls": 11.0,
            "tasks": [
                {
                    "name": "stable",
                    "resolved": True,
                    "duration_sec": 11.0,
                    "model_steps": 6,
                    "usage": {
                        "total_tokens": 110,
                    },
                },
                {
                    "name": "flaky",
                    "resolved": False,
                    "duration_sec": 22.0,
                    "model_steps": 9,
                    "usage": {
                        "total_tokens": 220,
                    },
                },
            ],
        },
    ]

    report = aggregate_suite_rounds(
        summaries,
        labels=[
            "pass_at_1",
            "variance-1",
        ],
    )

    assert len(report.rounds) == 2
    assert abs(
        report.mean_resolved_rate
        - 0.9
    ) < 1e-9
    assert (
        report.stdev_resolved_rate
        is not None
    )
    assert "flaky" in (
        report.unstable_tasks
    )
    assert "stable" not in (
        report.unstable_tasks
    )

    text = format_multi_round_report(
        report
    )

    assert "90.0%" in text
    assert "flaky" in text


def test_discover_v5_style_rounds(
    tmp_path: Path,
):

    sealed = (
        tmp_path
        / "benchmark-summary.json"
    )

    sealed.write_text(
        "{}",
        encoding="utf-8",
    )

    run_dir = (
        tmp_path
        / "variance"
        / "runs"
        / "20260101-000000"
    )

    run_dir.mkdir(
        parents=True
    )

    (
        run_dir
        / "benchmark-summary.json"
    ).write_text(
        "{}",
        encoding="utf-8",
    )

    # Duplicate at variance root should be ignored
    # when runs/ exists.
    (
        tmp_path
        / "variance"
        / "benchmark-summary-dup.json"
    ).write_text(
        "{}",
        encoding="utf-8",
    )

    paths = discover_v5_style_rounds(
        tmp_path
    )

    assert paths[0] == sealed
    assert len(paths) == 2
    assert paths[1] == (
        run_dir
        / "benchmark-summary.json"
    )


def test_ablation_variants():

    variants = list_ablation_variants(
        max_steps=40,
    )

    assert [
        variant.name
        for variant in variants
    ] == [
        "full",
        "no_validation_guard",
        "no_truncation_recovery",
        "no_apply_patch",
    ]

    no_guard = build_ablation_variant(
        "no_validation_guard",
        max_steps=40,
    )

    assert (
        no_guard.agent_config
        .require_validation_after_change
        is False
    )

    assert (
        no_guard.agent_config
        .validation_guard_limit
        == 0
    )

    no_trunc = build_ablation_variant(
        "no_truncation_recovery",
        max_steps=40,
    )

    assert (
        no_trunc.agent_config
        .truncation_recovery_limit
        == 0
    )

    no_patch = build_ablation_variant(
        "no_apply_patch",
        max_steps=40,
    )

    assert (
        no_patch.include_apply_patch
        is False
    )


def test_registry_can_omit_apply_patch(
    tmp_path: Path,
):

    workspace = Workspace(
        tmp_path
    )

    full = create_default_registry(
        workspace
    )

    assert "apply_patch" in (
        full.names()
    )

    ablated = create_default_registry(
        workspace,
        include_apply_patch=False,
    )

    assert "apply_patch" not in (
        ablated.names()
    )
    assert "write_file" in (
        ablated.names()
    )
