from __future__ import annotations

import copy
import json

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class TraceEvent:
    """
    One observable event during an agent run.

    Private model reasoning is intentionally not stored.
    """

    kind: str

    step: int

    tool_call_id: Optional[str] = None

    tool_name: Optional[str] = None

    ok: Optional[bool] = None

    arguments: Dict[str, Any] = field(
        default_factory=dict
    )

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    output_preview: str = ""


class AgentTrace:
    """
    Structured execution trace for one MiniCoder run.
    """

    def __init__(
        self,
        task: str,
        max_preview_chars: int = 2000,
    ) -> None:

        self.task = task

        self.max_preview_chars = (
            max_preview_chars
        )

        self.events: List[
            TraceEvent
        ] = []

    def record_model_response(
        self,
        step: int,
        finish_reason: str,
        tool_call_count: int,
        usage: Dict[str, Any],
    ) -> None:

        self.events.append(
            TraceEvent(
                kind="model_response",
                step=step,
                metadata={
                    "finish_reason": (
                        finish_reason
                    ),
                    "tool_call_count": (
                        tool_call_count
                    ),
                    "usage": copy.deepcopy(
                        usage
                    ),
                },
            )
        )

    def record_tool_call(
        self,
        step: int,
        tool_call_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> None:

        self.events.append(
            TraceEvent(
                kind="tool_call",
                step=step,
                tool_call_id=(
                    tool_call_id
                ),
                tool_name=tool_name,
                arguments=(
                    self._safe_arguments(
                        arguments
                    )
                ),
            )
        )

    def record_tool_result(
        self,
        step: int,
        tool_call_id: str,
        tool_name: str,
        ok: bool,
        output: str,
        metadata: Dict[str, Any],
    ) -> None:

        self.events.append(
            TraceEvent(
                kind="tool_result",
                step=step,
                tool_call_id=(
                    tool_call_id
                ),
                tool_name=tool_name,
                ok=ok,
                metadata=copy.deepcopy(
                    metadata
                ),
                output_preview=(
                    self._preview(
                        output
                    )
                ),
            )
        )

    def record_control_event(
        self,
        step: int,
        event_name: str,
        metadata: Optional[
            Dict[str, Any]
        ] = None,
    ) -> None:

        if metadata is None:
            metadata = {}

        event_metadata = copy.deepcopy(
            metadata
        )

        event_metadata[
            "event"
        ] = event_name

        self.events.append(
            TraceEvent(
                kind="control",
                step=step,
                metadata=event_metadata,
            )
        )

    def failure_counts(
        self,
    ) -> Dict[str, int]:

        counts: Dict[
            str,
            int,
        ] = {}

        for event in self.events:

            if (
                event.kind
                != "tool_result"
            ):
                continue

            if event.ok is not False:
                continue

            error_type = (
                event.metadata.get(
                    "error_type"
                )
            )

            if not isinstance(
                error_type,
                str,
            ):
                error_type = (
                    "command_or_tool_failure"
                )

            counts[error_type] = (
                counts.get(
                    error_type,
                    0,
                )
                + 1
            )

        return counts

    def to_dict(
        self,
    ) -> Dict[str, Any]:

        return {
            "task": self.task,
            "events": [
                asdict(event)
                for event
                in self.events
            ],
            "failure_counts": (
                self.failure_counts()
            ),
        }

    def save_json(
        self,
        path: Path,
    ) -> None:

        path = Path(
            path
        )

        if path.parent != Path("."):
            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        serialized = json.dumps(
            self.to_dict(),
            ensure_ascii=False,
            indent=2,
        )

        path.write_text(
            serialized + "\n",
            encoding="utf-8",
        )

    def _preview(
        self,
        text: str,
    ) -> str:

        if not isinstance(
            text,
            str,
        ):
            text = str(
                text
            )

        if (
            len(text)
            <= self.max_preview_chars
        ):
            return text

        return (
            text[
                :self.max_preview_chars
            ]
            + "\n... <preview truncated> ..."
        )

    def _safe_arguments(
        self,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Keep useful debugging information without storing huge
        generated source-code blocks in every trace.
        """

        safe: Dict[
            str,
            Any,
        ] = {}

        large_text_fields = {
            "content",
            "old_text",
            "new_text",
        }

        for key, value in (
            arguments.items()
        ):

            if (
                key in large_text_fields
                and isinstance(
                    value,
                    str,
                )
            ):

                safe[key] = {
                    "chars": len(
                        value
                    ),
                    "preview": (
                        self._preview(
                            value
                        )
                    ),
                }

            else:

                safe[key] = (
                    copy.deepcopy(
                        value
                    )
                )

        return safe