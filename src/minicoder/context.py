from __future__ import annotations

import copy
import json

from typing import Any, Dict, List


class ContextError(RuntimeError):
    """
    Raised when conversation history is structurally invalid.
    """


def truncate_text(
    text: str,
    max_chars: int,
) -> str:
    """
    Truncate long text while preserving both the beginning
    and the end.

    Keeping the tail is especially useful for command output,
    because test summaries and traceback conclusions often
    appear near the end.
    """

    if max_chars <= 0:
        return ""

    if len(text) <= max_chars:
        return text

    marker = (
        "\n... <truncated> ...\n"
    )

    if max_chars <= len(marker) + 20:
        return text[:max_chars]

    available = (
        max_chars - len(marker)
    )

    head_size = (
        available // 3
    )

    tail_size = (
        available - head_size
    )

    return (
        text[:head_size]
        + marker
        + text[-tail_size:]
    )


class ConversationContext:
    """
    Stores one MiniCoder conversation.

    Tool-call structure and assistant reasoning fields are
    preserved so DeepSeek can continue tool-calling correctly.
    """

    def __init__(
        self,
        system_prompt: str,
        user_task: str,
        max_tool_output_chars: int = 12000,
        max_context_chars: int = 60000,
    ) -> None:

        if not system_prompt.strip():
            raise ContextError(
                "system_prompt must not be empty."
            )

        if not user_task.strip():
            raise ContextError(
                "user_task must not be empty."
            )

        if max_tool_output_chars <= 0:
            raise ContextError(
                "max_tool_output_chars must be positive."
            )

        if max_context_chars <= 0:
            raise ContextError(
                "max_context_chars must be positive."
            )

        self.max_tool_output_chars = (
            max_tool_output_chars
        )

        self.max_context_chars = (
            max_context_chars
        )

        self._messages: List[
            Dict[str, Any]
        ] = [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_task,
            },
        ]

    def add_assistant(
        self,
        message: Dict[str, Any],
    ) -> None:
        """
        Preserve the complete assistant message returned by
        DeepSeek, including reasoning_content and tool_calls.
        """

        if not isinstance(
            message,
            dict,
        ):
            raise ContextError(
                "Assistant message must be a dictionary."
            )

        if (
            message.get("role")
            != "assistant"
        ):
            raise ContextError(
                "Assistant message must have role='assistant'."
            )

        self._messages.append(
            copy.deepcopy(
                message
            )
        )

    def add_tool_result(
        self,
        tool_call_id: str,
        content: str,
    ) -> None:

        if not isinstance(
            tool_call_id,
            str,
        ) or not tool_call_id:

            raise ContextError(
                "tool_call_id must be a non-empty string."
            )

        if not isinstance(
            content,
            str,
        ):
            content = str(content)

        content = truncate_text(
            content,
            self.max_tool_output_chars,
        )

        self._messages.append(
            {
                "role": "tool",
                "tool_call_id": (
                    tool_call_id
                ),
                "content": content,
            }
        )

    def add_user(
        self,
        content: str,
    ) -> None:

        if not isinstance(
            content,
            str,
        ) or not content.strip():

            raise ContextError(
                "User message must be a non-empty string."
            )

        self._messages.append(
            {
                "role": "user",
                "content": content,
            }
        )

    def build_messages(
        self,
    ) -> List[Dict[str, Any]]:
        """
        Return a safe copy for the next model request.

        The context budget here is intentionally a soft budget.
        We compact old tool observations, but never remove
        assistant tool-call messages or reasoning_content that
        DeepSeek requires for protocol correctness.
        """

        messages = copy.deepcopy(
            self._messages
        )

        self._compact_tool_outputs(
            messages
        )

        return messages

    def message_count(
        self,
    ) -> int:
        return len(
            self._messages
        )

    def estimated_chars(
        self,
    ) -> int:
        return self._estimate_chars(
            self._messages
        )

    def _compact_tool_outputs(
        self,
        messages: List[
            Dict[str, Any]
        ],
    ) -> None:

        if (
            self._estimate_chars(messages)
            <= self.max_context_chars
        ):
            return

        tool_indexes = [
            index
            for index, message
            in enumerate(messages)
            if message.get("role")
            == "tool"
        ]

        if not tool_indexes:
            return

        # Preserve the newest tool result with more detail.
        older_indexes = (
            tool_indexes[:-1]
        )

        for max_chars in (
            4000,
            2000,
            1000,
        ):

            for index in older_indexes:

                content = messages[
                    index
                ].get(
                    "content",
                    "",
                )

                if isinstance(
                    content,
                    str,
                ):
                    messages[index][
                        "content"
                    ] = truncate_text(
                        content,
                        max_chars,
                    )

            if (
                self._estimate_chars(
                    messages
                )
                <= self.max_context_chars
            ):
                return

        # If still above the soft budget, compact the latest
        # observation as well, but keep all protocol messages.
        latest_index = (
            tool_indexes[-1]
        )

        latest_content = messages[
            latest_index
        ].get(
            "content",
            "",
        )

        if isinstance(
            latest_content,
            str,
        ):
            messages[
                latest_index
            ]["content"] = truncate_text(
                latest_content,
                4000,
            )

    def _estimate_chars(
        self,
        messages: List[
            Dict[str, Any]
        ],
    ) -> int:

        try:
            serialized = json.dumps(
                messages,
                ensure_ascii=False,
                default=str,
            )

        except (
            TypeError,
            ValueError,
        ):
            return sum(
                len(str(message))
                for message
                in messages
            )

        return len(
            serialized
        )