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
            max_steps=10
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