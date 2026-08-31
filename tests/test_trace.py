import json

from pathlib import Path

from minicoder.trace import (
    AgentTrace,
)


def test_trace_records_tool_events():
    trace = AgentTrace(
        task="Add feature."
    )

    trace.record_tool_call(
        step=1,
        tool_call_id="call_1",
        tool_name="read_file",
        arguments={
            "path": "src/app.py",
        },
    )

    trace.record_tool_result(
        step=1,
        tool_call_id="call_1",
        tool_name="read_file",
        ok=True,
        output="file contents",
        metadata={
            "path": "src/app.py",
        },
    )

    assert len(
        trace.events
    ) == 2

    assert (
        trace.events[0].tool_name
        == "read_file"
    )

    assert (
        trace.events[1].ok
        is True
    )


def test_trace_counts_failures():
    trace = AgentTrace(
        task="Task."
    )

    trace.record_tool_result(
        step=1,
        tool_call_id="call_1",
        tool_name="read_file",
        ok=False,
        output="missing",
        metadata={
            "error_type": (
                "tool_error"
            ),
        },
    )

    trace.record_tool_result(
        step=2,
        tool_call_id="call_2",
        tool_name="apply_patch",
        ok=False,
        output="bad patch",
        metadata={
            "error_type": (
                "tool_error"
            ),
        },
    )

    trace.record_tool_result(
        step=3,
        tool_call_id="call_3",
        tool_name="run_command",
        ok=False,
        output="Command exited with code 1",
        metadata={
            "error_type": (
                "command_failed"
            ),
        },
    )

    trace.record_tool_result(
        step=4,
        tool_call_id="call_4",
        tool_name="run_command",
        ok=False,
        output="timed out",
        metadata={
            "error_type": (
                "command_timeout"
            ),
        },
    )

    assert (
        trace.failure_counts()
        == {
            "tool_error": 2,
            "command_failed": 1,
            "command_timeout": 1,
        }
    )


def test_trace_summarizes_large_write_content():
    trace = AgentTrace(
        task="Task.",
        max_preview_chars=100,
    )

    trace.record_tool_call(
        step=1,
        tool_call_id="call_1",
        tool_name="write_file",
        arguments={
            "path": "app.py",
            "content": (
                "A" * 5000
            ),
        },
    )

    content = (
        trace.events[0]
        .arguments["content"]
    )

    assert (
        content["chars"]
        == 5000
    )

    assert (
        len(
            content["preview"]
        )
        < 200
    )


def test_trace_records_control_event():
    trace = AgentTrace(
        task="Task."
    )

    trace.record_control_event(
        step=14,
        event_name=(
            "validation_guard"
        ),
        metadata={
            "change_revision": 4,
        },
    )

    event = (
        trace.events[0]
    )

    assert (
        event.kind
        == "control"
    )

    assert (
        event.step
        == 14
    )

    assert (
        event.metadata
        == {
            "event": (
                "validation_guard"
            ),
            "change_revision": 4,
        }
    )


def test_trace_saves_json(
    tmp_path: Path,
):
    trace = AgentTrace(
        task="Task."
    )

    trace.record_model_response(
        step=1,
        finish_reason="stop",
        tool_call_count=0,
        usage={
            "total_tokens": 10,
        },
    )

    output_path = (
        tmp_path / "trace.json"
    )

    trace.save_json(
        output_path
    )

    loaded = json.loads(
        output_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        loaded["task"]
        == "Task."
    )

    assert (
        loaded["events"][0][
            "kind"
        ]
        == "model_response"
    )