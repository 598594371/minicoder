import os

from pathlib import Path

import pytest

from minicoder.config import (
    DeepSeekConfig,
)

from minicoder.model.client import (
    DeepSeekClient,
    ModelError,
)


def make_client(
    monkeypatch,
) -> DeepSeekClient:

    monkeypatch.setenv(
        "DEEPSEEK_API_KEY",
        "test-key",
    )

    config = DeepSeekConfig(
        model="deepseek-v4-pro",
        thinking_enabled=True,
    )

    return DeepSeekClient(
        config
    )


def test_client_requires_api_key(
    monkeypatch,
) -> None:

    monkeypatch.delenv(
        "DEEPSEEK_API_KEY",
        raising=False,
    )

    config = DeepSeekConfig()

    with pytest.raises(
        ModelError,
        match="Missing DeepSeek API key",
    ):
        DeepSeekClient(
            config
        )


def test_convert_tools(
    monkeypatch,
) -> None:

    client = make_client(
        monkeypatch
    )

    definitions = [
        {
            "name": "read_file",
            "description": "Read a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                    },
                },
                "required": [
                    "path",
                ],
            },
        }
    ]

    tools = client._convert_tools(
        definitions
    )

    assert tools == [
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read a file.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                        },
                    },
                    "required": [
                        "path",
                    ],
                },
            },
        }
    ]


def test_parse_final_response(
    monkeypatch,
) -> None:

    client = make_client(
        monkeypatch
    )

    data = {
        "choices": [
            {
                "finish_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": (
                        "Task complete."
                    ),
                    "reasoning_content": (
                        "private reasoning"
                    ),
                },
            }
        ],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
        },
    }

    response = (
        client._parse_response(
            data
        )
    )

    assert (
        response.content
        == "Task complete."
    )

    assert (
        response.has_tool_calls
        is False
    )

    assert (
        response.finish_reason
        == "stop"
    )

    assert (
        response.reasoning_content
        == "private reasoning"
    )

    assert (
        response.assistant_message[
            "reasoning_content"
        ]
        == "private reasoning"
    )

    assert (
        response.usage[
            "total_tokens"
        ]
        == 120
    )


def test_parse_tool_call(
    monkeypatch,
) -> None:

    client = make_client(
        monkeypatch
    )

    data = {
        "choices": [
            {
                "finish_reason": (
                    "tool_calls"
                ),
                "message": {
                    "role": (
                        "assistant"
                    ),
                    "content": "",
                    "reasoning_content": (
                        "I should inspect the file."
                    ),
                    "tool_calls": [
                        {
                            "id": "call_123",
                            "type": "function",
                            "function": {
                                "name": "read_file",
                                "arguments": (
                                    '{"path": "src/app.py"}'
                                ),
                            },
                        }
                    ],
                },
            }
        ],
        "usage": {},
    }

    response = (
        client._parse_response(
            data
        )
    )

    assert response.has_tool_calls

    assert len(
        response.tool_calls
    ) == 1

    call = (
        response.tool_calls[0]
    )

    assert (
        call.id
        == "call_123"
    )

    assert (
        call.name
        == "read_file"
    )

    assert call.arguments == {
        "path": "src/app.py",
    }

    assert (
        call.parse_error
        is None
    )

    assert (
        "reasoning_content"
        in response.assistant_message
    )

    assert (
        "tool_calls"
        in response.assistant_message
    )


def test_invalid_tool_json_is_preserved(
    monkeypatch,
) -> None:

    client = make_client(
        monkeypatch
    )

    data = {
        "choices": [
            {
                "finish_reason": (
                    "tool_calls"
                ),
                "message": {
                    "role": "assistant",
                    "content": "",
                    "reasoning_content": (
                        "Need to inspect."
                    ),
                    "tool_calls": [
                        {
                            "id": "call_bad",
                            "type": "function",
                            "function": {
                                "name": (
                                    "read_file"
                                ),
                                "arguments": (
                                    '{"path":'
                                ),
                            },
                        }
                    ],
                },
            }
        ],
    }

    response = (
        client._parse_response(
            data
        )
    )

    call = (
        response.tool_calls[0]
    )

    assert (
        call.is_valid
        is False
    )

    assert (
        call.arguments
        == {}
    )

    assert (
        call.parse_error
        is not None
    )


def test_complete_builds_deepseek_payload(
    monkeypatch,
) -> None:

    client = make_client(
        monkeypatch
    )

    captured = {}

    def fake_post_json(
        payload,
    ):
        captured.update(
            payload
        )

        return {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": "done",
                        "reasoning_content": (
                            "reasoning"
                        ),
                    },
                }
            ]
        }

    monkeypatch.setattr(
        client,
        "_post_json",
        fake_post_json,
    )

    response = client.complete(
        messages=[
            {
                "role": "user",
                "content": (
                    "Inspect the repository."
                ),
            }
        ],
        tool_definitions=[
            {
                "name": "list_files",
                "description": (
                    "List repository files."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            }
        ],
    )

    assert (
        captured["model"]
        == "deepseek-v4-pro"
    )

    assert (
        captured["stream"]
        is False
    )

    assert captured["thinking"] == {
        "type": "enabled",
    }

    assert (
        captured[
            "reasoning_effort"
        ]
        == "high"
    )

    assert (
        captured["tool_choice"]
        == "auto"
    )

    assert (
        captured["tools"][0][
            "type"
        ]
        == "function"
    )

    assert (
        response.content
        == "done"
    )