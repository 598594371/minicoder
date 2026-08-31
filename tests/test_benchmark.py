from minicoder.benchmark import (
    BenchmarkTaskResult,
    aggregate_benchmark_results,
    load_benchmark_manifest,
)

from pathlib import Path


def make_result(
    name,
    resolved,
    steps,
    calls,
    failures,
):
    return BenchmarkTaskResult(
        name=name,
        category="feature",
        resolved=resolved,
        clean_completion=(
            resolved
        ),
        agent_completed=True,
        validation_passed=True,
        visible_passed=True,
        acceptance_passed=(
            resolved
        ),
        model_steps=steps,
        tool_calls=calls,
        tool_failures=failures,
        duration_sec=1.0,
        usage={
            "total_tokens": 100,
        },
    )


def test_aggregate_benchmark_results():

    summary = (
        aggregate_benchmark_results(
            benchmark_name=(
                "controlled-v1"
            ),
            split="dev",
            results=[
                make_result(
                    "a",
                    True,
                    10,
                    12,
                    1,
                ),
                make_result(
                    "b",
                    False,
                    20,
                    30,
                    3,
                ),
            ],
            total_duration_sec=10.0,
        )
    )

    assert (
        summary.task_count
        == 2
    )

    assert (
        summary.resolved_count
        == 1
    )

    assert (
        summary.resolved_rate
        == 0.5
    )

    assert (
        summary.pass_at_1
        is None
    )

    assert (
        summary.sealed
        is False
    )

    assert (
        summary.mean_model_steps
        == 15.0
    )

    assert (
        summary.mean_tool_calls
        == 21.0
    )

    assert (
        summary.mean_tool_failures
        == 2.0
    )

    assert (
        summary.total_usage[
            "total_tokens"
        ]
        == 200
    )


def test_heldout_aggregate_sets_pass_at_1():

    summary = (
        aggregate_benchmark_results(
            benchmark_name=(
                "controlled-v1"
            ),
            split="heldout",
            results=[
                make_result(
                    "a",
                    True,
                    10,
                    10,
                    0,
                ),
                make_result(
                    "b",
                    True,
                    10,
                    10,
                    0,
                ),
                make_result(
                    "c",
                    False,
                    10,
                    10,
                    0,
                ),
            ],
            total_duration_sec=3.0,
            experiment_version=1,
            agent_commit="abc123",
        )
    )

    assert (
        summary.resolved_count
        == 2
    )

    assert (
        summary.pass_at_1
        == summary.resolved_rate
    )

    assert (
        abs(
            summary.pass_at_1
            - (2 / 3)
        )
        < 1e-9
    )

    assert (
        summary.sealed
        is True
    )

    assert (
        summary.experiment_version
        == 1
    )

    assert (
        summary.agent_commit
        == "abc123"
    )


def test_load_benchmark_manifest_requires_version(
    tmp_path: Path,
):

    path = (
        tmp_path
        / "manifest.json"
    )

    path.write_text(
        '{\n'
        '  "name": "controlled-v1",\n'
        '  "version": 1,\n'
        '  "development_tasks": [],\n'
        '  "heldout_tasks": []\n'
        '}\n',
        encoding="utf-8",
    )

    data = (
        load_benchmark_manifest(
            path
        )
    )

    assert (
        data["version"]
        == 1
    )


def test_assert_heldout_ready_rejects_empty_tasks(
    tmp_path: Path,
):
    from minicoder.benchmark import (
        assert_heldout_ready,
    )
    import pytest

    with pytest.raises(
        ValueError,
        match="heldout_tasks is empty",
    ):
        assert_heldout_ready(
            tmp_path,
            {
                "name": "controlled-v1",
                "version": 1,
                "heldout_tasks": [],
            },
        )


def test_assert_repeat_policy_dev_cap():
    from minicoder.benchmark import (
        assert_repeat_policy,
    )
    import pytest

    assert_repeat_policy(
        "dev",
        1,
    )

    assert_repeat_policy(
        "dev",
        3,
    )

    with pytest.raises(
        ValueError,
        match="at most 3",
    ):
        assert_repeat_policy(
            "dev",
            4,
        )


def test_assert_repeat_policy_heldout_pass_at_1_only():
    from minicoder.benchmark import (
        assert_repeat_policy,
    )
    import pytest

    assert_repeat_policy(
        "heldout",
        1,
        mode="pass_at_1",
    )

    assert_repeat_policy(
        "heldout",
        1,
        mode="variance",
    )

    with pytest.raises(
        ValueError,
        match="exactly 1",
    ):
        assert_repeat_policy(
            "heldout",
            2,
            mode="pass_at_1",
        )


def test_heldout_variance_aggregate_not_sealed():

    summary = (
        aggregate_benchmark_results(
            benchmark_name=(
                "controlled-v1"
            ),
            split="heldout",
            results=[
                make_result(
                    "a",
                    True,
                    10,
                    10,
                    0,
                ),
            ],
            total_duration_sec=1.0,
            experiment_version=1,
            agent_commit="abc123",
            mode="variance",
            repeats=1,
        )
    )

    assert (
        summary.sealed
        is False
    )

    assert (
        summary.pass_at_1
        is None
    )

    assert (
        summary.mode
        == "variance"
    )
