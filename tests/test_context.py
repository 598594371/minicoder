from minicoder.context import (
    ConversationContext,
    truncate_text,
)


def test_truncate_text_keeps_head_and_tail():
    text = (
        "A" * 1000
        + "MIDDLE"
        + "Z" * 1000
    )

    result = truncate_text(
        text,
        200,
    )

    assert len(result) <= 200

    assert result.startswith(
        "A"
    )

    assert result.endswith(
        "Z"
    )

    assert (
        "<truncated>"
        in result
    )


def test_context_initial_messages():
    context = ConversationContext(
        system_prompt="system",
        user_task="build feature",
    )

    messages = (
        context.build_messages()
    )

    assert len(messages) == 2

    assert (
        messages[0]["role"]
        == "system"
    )

    assert (
        messages[1]["role"]
        == "user"
    )


def test_context_preserves_reasoning_content():
    context = ConversationContext(
        system_prompt="system",
        user_task="task",
    )

    context.add_assistant(
        {
            "role": "assistant",
            "content": "",
            "reasoning_content": (
                "internal reasoning"
            ),
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "read_file",
                        "arguments": (
                            '{"path":"app.py"}'
                        ),
                    },
                }
            ],
        }
    )

    context.add_tool_result(
        "call_1",
        "file contents",
    )

    messages = (
        context.build_messages()
    )

    assistant_message = (
        messages[2]
    )

    assert (
        assistant_message[
            "reasoning_content"
        ]
        == "internal reasoning"
    )

    assert (
        assistant_message[
            "tool_calls"
        ][0]["id"]
        == "call_1"
    )

    assert (
        messages[3][
            "tool_call_id"
        ]
        == "call_1"
    )


def test_context_truncates_tool_output():
    context = ConversationContext(
        system_prompt="system",
        user_task="task",
        max_tool_output_chars=500,
    )

    context.add_tool_result(
        "call_1",
        "A" * 5000,
    )

    messages = (
        context.build_messages()
    )

    content = (
        messages[-1]["content"]
    )

    assert len(content) <= 500

    assert (
        "<truncated>"
        in content
    )


def test_context_can_add_followup_user_message():
    context = ConversationContext(
        system_prompt="system",
        user_task="task",
    )

    context.add_assistant(
        {
            "role": "assistant",
            "content": "Done.",
        }
    )

    context.add_user(
        "Please validate the latest changes."
    )

    messages = (
        context.build_messages()
    )

    assert (
        messages[-1]["role"]
        == "user"
    )

    assert (
        "validate"
        in messages[-1]["content"]
    )