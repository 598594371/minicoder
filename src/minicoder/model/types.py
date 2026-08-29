from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    """
    One tool call requested by the language model.
    """

    id: str

    name: str

    arguments: Dict[str, Any] = field(
        default_factory=dict
    )

    raw_arguments: str = ""

    parse_error: Optional[str] = None

    @property
    def is_valid(
        self,
    ) -> bool:
        return self.parse_error is None


@dataclass
class ModelResponse:
    """
    Provider-normalized response returned to the agent.

    assistant_message preserves the exact fields that need
    to be sent back to DeepSeek in the next round, including
    reasoning_content and tool_calls.
    """

    content: Optional[str]

    tool_calls: List[ToolCall]

    finish_reason: str

    assistant_message: Dict[str, Any]

    usage: Dict[str, Any] = field(
        default_factory=dict
    )

    @property
    def has_tool_calls(
        self,
    ) -> bool:
        return bool(
            self.tool_calls
        )

    @property
    def reasoning_content(
        self,
    ) -> Optional[str]:
        value = self.assistant_message.get(
            "reasoning_content"
        )

        if isinstance(
            value,
            str,
        ):
            return value

        return None