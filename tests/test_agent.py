from __future__ import annotations

import copy
import json

from pathlib import Path
from typing import Any, Dict, List

from minicoder.agent import (
    MiniCoderAgent,
)

from minicoder.config import (
    AgentConfig,
)

from minicoder.model.client import (
    ModelClient,
)

from minicoder.model.types import (
    ModelResponse,
    ToolCall,
)

from minicoder.tools.base import (
    Workspace,
)

from minicoder.tools.registry import (
    create_default_registry,
)


class ScriptedModelClient(
    ModelClient
):

    def __init__(
        self,
        responses: List[
            ModelResponse
        ],
    ) -> None:

        self.responses = list(
            responses
        )

        self.requests: List[
            Dict[str, Any]
        ] = []

    def complete(
        self,
        messages,
        tool_definitions,
    ) -> ModelResponse:

        self.requests.append(
            {
                "messages": (
                    copy.deepcopy(
                        messages
                    )
                ),
                "tool_definitions": (
                    copy.deepcopy(
                        tool_definitions
                    )
                ),
            }
        )

        if not self.responses:
            raise AssertionError(
                "No scripted response remains."
            )

        return self.responses.pop(
            0
        )


def tool_response(
    call_id: str,
    name: str,
    arguments: Dict[str, Any],
) -> ModelResponse:

    raw_arguments = json.dumps(
        arguments
    )

    raw_call = {
        "id": call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": (
                raw_arguments
            ),
        },
    }

    return ModelResponse(
        content="",
        tool_calls=[
            ToolCall(
                id=call_id,
                name=name,
                arguments=arguments,
                raw_arguments=(
                    raw_arguments
                ),
            )
        ],
        finish_reason="tool_calls",
        assistant_message={
            "role": "assistant",
            "content": "",
            "reasoning_content": (
                "hidden reasoning"
            ),
            "tool_calls": [
                raw_call
            ],
        },
        usage={
            "total_tokens": 10,
        },
    )


def final_response(
    content: str = "Task complete.",
) -> ModelResponse:

    return ModelResponse(
        content=content,
        tool_calls=[],
        finish_reason="stop",
        assistant_message={
            "role": "assistant",
            "content": content,
            "reasoning_content": (
                "hidden final reasoning"
            ),
        },
        usage={
            "total_tokens": 5,
        },
    )


def test_agent_executes_tool_loop(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_write",
                "write_file",
                {
                    "path": (
                        "answer.txt"
                    ),
                    "content": (
                        "hello\n"
                    ),
                },
            ),
            tool_response(
                "call_read",
                "read_file",
                {
                    "path": (
                        "answer.txt"
                    ),
                },
            ),
            final_response(),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            require_validation_after_change=False,
        ),
    )

    result = agent.run(
        "Create answer.txt containing hello."
    )

    assert result.completed

    assert (
        result.termination_reason
        == "completed"
    )

    assert result.steps == 3

    assert result.tool_calls == 2

    assert (
        tmp_path
        / "answer.txt"
    ).read_text(
        encoding="utf-8"
    ) == "hello\n"

    assert (
        result.trace
        is not None
    )

    assert len(
        result.trace.events
    ) > 0


def test_agent_preserves_reasoning_and_tool_result(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_1",
                "write_file",
                {
                    "path": "a.txt",
                    "content": "A",
                },
            ),
            final_response(),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            require_validation_after_change=False,
        ),
    )

    result = agent.run(
        "Create a.txt."
    )

    assert result.completed

    second_request = (
        model.requests[1][
            "messages"
        ]
    )

    assistant_messages = [
        message
        for message
        in second_request
        if message.get(
            "role"
        ) == "assistant"
    ]

    assert (
        assistant_messages[0][
            "reasoning_content"
        ]
        == "hidden reasoning"
    )

    tool_messages = [
        message
        for message
        in second_request
        if message.get(
            "role"
        ) == "tool"
    ]

    assert len(
        tool_messages
    ) == 1

    assert (
        tool_messages[0][
            "tool_call_id"
        ]
        == "call_1"
    )


def test_agent_recovers_from_invalid_tool_json(
    tmp_path: Path,
) -> None:

    raw_call = {
        "id": "bad_call",
        "type": "function",
        "function": {
            "name": "read_file",
            "arguments": '{"path":',
        },
    }

    bad_response = ModelResponse(
        content="",
        tool_calls=[
            ToolCall(
                id="bad_call",
                name="read_file",
                arguments={},
                raw_arguments=(
                    '{"path":'
                ),
                parse_error=(
                    "Invalid JSON"
                ),
            )
        ],
        finish_reason="tool_calls",
        assistant_message={
            "role": "assistant",
            "content": "",
            "reasoning_content": (
                "hidden reasoning"
            ),
            "tool_calls": [
                raw_call
            ],
        },
    )

    model = ScriptedModelClient(
        [
            bad_response,
            final_response(
                "Recovered."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
    )

    result = agent.run(
        "Inspect the repository."
    )

    assert result.completed

    assert (
        result.tool_failures
        == 1
    )

    second_request = (
        model.requests[1][
            "messages"
        ]
    )

    tool_message = [
        message
        for message
        in second_request
        if message.get(
            "role"
        ) == "tool"
    ][0]

    assert (
        "Invalid JSON"
        in tool_message[
            "content"
        ]
    )


def test_agent_repeated_action_guard(
    tmp_path: Path,
) -> None:

    (
        tmp_path / "a.txt"
    ).write_text(
        "hello\n",
        encoding="utf-8",
    )

    responses = [
        tool_response(
            "call_1",
            "read_file",
            {
                "path": "a.txt",
            },
        ),
        tool_response(
            "call_2",
            "read_file",
            {
                "path": "a.txt",
            },
        ),
        tool_response(
            "call_3",
            "read_file",
            {
                "path": "a.txt",
            },
        ),
        final_response(),
    ]

    model = ScriptedModelClient(
        responses
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            repeated_action_limit=2,
        ),
    )

    result = agent.run(
        "Inspect a.txt."
    )

    assert result.completed

    assert (
        result.tool_failures
        == 1
    )

    fourth_request = (
        model.requests[3][
            "messages"
        ]
    )

    repeated_messages = [
        message
        for message
        in fourth_request
        if (
            message.get(
                "role"
            ) == "tool"
            and (
                "Repeated-action guard"
                in message.get(
                    "content",
                    "",
                )
            )
        )
    ]

    assert len(
        repeated_messages
    ) == 1


def test_agent_stops_at_max_steps(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_1",
                "list_files",
                {},
            ),
            tool_response(
                "call_2",
                "list_files",
                {},
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=2,
            repeated_action_limit=10,
        ),
    )

    result = agent.run(
        "Inspect forever."
    )

    assert (
        result.completed
        is False
    )

    assert (
        result.termination_reason
        == "max_steps"
    )

    assert (
        result.steps
        == 2
    )


def test_validation_guard_intercepts_unvalidated_final(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_write",
                "write_file",
                {
                    "path": "a.txt",
                    "content": "A",
                },
            ),
            final_response(
                "Done without tests."
            ),
            tool_response(
                "call_test",
                "run_command",
                {
                    "command": [
                        "{python}",
                        "-m",
                        "compileall",
                        ".",
                    ],
                },
            ),
            final_response(
                "Validated."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    events: List[str] = []

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            validation_guard_limit=2,
        ),
        on_event=events.append,
    )

    result = agent.run(
        "Create a.txt and validate."
    )

    assert result.completed

    assert (
        result.termination_reason
        == "completed"
    )

    assert (
        result.repo_changed
        is True
    )

    assert (
        result.validation_attempted
        is True
    )

    assert (
        result.validation_passed
        is True
    )

    assert any(
        "Validation guard" in event
        for event in events
    )

    control_events = [
        event
        for event
        in result.trace.events
        if (
            event.kind == "control"
            and event.metadata.get(
                "event"
            ) == "validation_guard"
        )
    ]

    assert len(
        control_events
    ) == 1

    reminder_messages = [
        message
        for message
        in model.requests[2][
            "messages"
        ]
        if (
            message.get("role")
            == "user"
            and "validate the current "
            "repository state"
            in message.get(
                "content",
                "",
            ).lower()
        )
    ]

    assert len(
        reminder_messages
    ) == 1


def test_validation_guard_exhaustion_marks_unvalidated(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_write",
                "write_file",
                {
                    "path": "a.txt",
                    "content": "A",
                },
            ),
            final_response(
                "First final."
            ),
            final_response(
                "Second final."
            ),
            final_response(
                "Third final."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            validation_guard_limit=2,
        ),
    )

    result = agent.run(
        "Create a.txt."
    )

    assert result.completed

    assert (
        result.termination_reason
        == "completed_unvalidated"
    )

    assert (
        result.repo_changed
        is True
    )

    assert (
        result.validation_passed
        is False
    )

    assert (
        result.final_answer
        == "Third final."
    )

    control_events = [
        event
        for event
        in result.trace.events
        if (
            event.kind == "control"
            and event.metadata.get(
                "event"
            ) == "validation_guard"
        )
    ]

    assert len(
        control_events
    ) == 2


def test_agent_requires_validation_after_change(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            tool_response(
                "call_write",
                "write_file",
                {
                    "path": "hello.py",
                    "content": (
                        "print('hello')\n"
                    ),
                },
            ),
            final_response(
                "Done."
            ),
            tool_response(
                "call_validate",
                "run_command",
                {
                    "command": [
                        "{python}",
                        "-m",
                        "compileall",
                        "-q",
                        ".",
                    ],
                },
            ),
            final_response(
                "Implemented and validated."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            validation_guard_limit=2,
        ),
    )

    result = agent.run(
        "Create hello.py."
    )

    assert result.completed

    assert (
        result.termination_reason
        == "completed"
    )

    assert (
        result.repo_changed
        is True
    )

    assert (
        result.validation_attempted
        is True
    )

    assert (
        result.validation_passed
        is True
    )

    assert result.steps == 4

    third_request = (
        model.requests[2][
            "messages"
        ]
    )

    assert (
        third_request[-1][
            "role"
        ]
        == "user"
    )

    assert (
        "validate"
        in third_request[-1][
            "content"
        ].lower()
    )


def test_edit_after_validation_requires_new_validation(
    tmp_path: Path,
) -> None:
    """
    A successful validation only covers the revision it saw.

    Editing afterward must invalidate that proof and force a
    fresh validation before the run can count as validated.
    """

    model = ScriptedModelClient(
        [
            tool_response(
                "call_write_1",
                "write_file",
                {
                    "path": "hello.py",
                    "content": (
                        "print('one')\n"
                    ),
                },
            ),
            tool_response(
                "call_validate_1",
                "run_command",
                {
                    "command": [
                        "{python}",
                        "-m",
                        "compileall",
                        "-q",
                        ".",
                    ],
                },
            ),
            tool_response(
                "call_patch",
                "apply_patch",
                {
                    "path": "hello.py",
                    "old_text": (
                        "print('one')"
                    ),
                    "new_text": (
                        "print('two')"
                    ),
                },
            ),
            final_response(
                "Done."
            ),
            tool_response(
                "call_validate_2",
                "run_command",
                {
                    "command": [
                        "{python}",
                        "-m",
                        "compileall",
                        "-q",
                        ".",
                    ],
                },
            ),
            final_response(
                "Done and validated."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=10,
            validation_guard_limit=2,
        ),
    )

    result = agent.run(
        "Create hello.py."
    )

    assert result.completed

    assert (
        result.termination_reason
        == "completed"
    )

    assert (
        result.validation_passed
        is True
    )

    assert result.steps == 6

    assert (
        result.final_answer
        == "Done and validated."
    )

    control_events = [
        event
        for event
        in result.trace.events
        if (
            event.kind == "control"
            and event.metadata.get(
                "event"
            ) == "validation_guard"
        )
    ]

    assert len(
        control_events
    ) == 1

    assert (
        control_events[0]
        .metadata[
            "change_revision"
        ]
        == 2
    )

    guard_request = (
        model.requests[4][
            "messages"
        ]
    )

    assert (
        "validate"
        in guard_request[-1][
            "content"
        ].lower()
    )
def truncated_response() -> ModelResponse:
    return ModelResponse(
        content="",
        tool_calls=[],
        finish_reason="length",
        assistant_message={
            "role": "assistant",
            "content": "",
            "reasoning_content": (
                "too much planning"
            ),
        },
        usage={
            "completion_tokens": 100,
            "reasoning_tokens": 100,
            "total_tokens": 100,
        },
    )


def test_agent_recovers_from_output_truncation(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            truncated_response(),
            final_response(
                "Recovered after truncation."
            ),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=5,
            truncation_recovery_limit=2,
        ),
    )

    result = agent.run(
        "Do something simple."
    )

    assert result.completed is True
    assert (
        result.termination_reason
        == "completed"
    )
    assert result.steps == 2
    assert (
        "Recovered after truncation."
        in result.final_answer
    )

    control_events = [
        event
        for event
        in result.trace.events
        if (
            event.kind == "control"
            and event.metadata.get(
                "event"
            ) == "truncation_recovery"
        )
    ]

    assert len(control_events) == 1

    recovery_request = (
        model.requests[1][
            "messages"
        ]
    )

    assert (
        "truncated"
        in recovery_request[-1][
            "content"
        ].lower()
    )


def test_agent_stops_after_truncation_budget(
    tmp_path: Path,
) -> None:

    model = ScriptedModelClient(
        [
            truncated_response(),
            truncated_response(),
            truncated_response(),
        ]
    )

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    agent = MiniCoderAgent(
        model=model,
        tools=registry,
        config=AgentConfig(
            max_steps=5,
            truncation_recovery_limit=2,
        ),
    )

    result = agent.run(
        "Do something simple."
    )

    assert result.completed is False
    assert (
        result.termination_reason
        == "model_output_truncated"
    )
    assert result.steps == 3
