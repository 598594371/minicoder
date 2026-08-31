from minicoder.benchmark import (
    BenchmarkTaskResult,
    aggregate_benchmark_results,
)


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