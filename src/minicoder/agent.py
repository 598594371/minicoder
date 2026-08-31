from __future__ import annotations

import json
import shlex

from dataclasses import dataclass, field
from typing import (
    Any,
    Callable,
    Dict,
    Optional,
)

from minicoder.config import (
    AgentConfig,
)

from minicoder.context import (
    ConversationContext,
)

from minicoder.model.client import (
    ModelClient,
    ModelError,
)

from minicoder.model.types import (
    ToolCall,
)

from minicoder.prompts import (
    SYSTEM_PROMPT,
    TRUNCATION_RECOVERY,
    VALIDATION_REMINDER,
)

from minicoder.tools.base import (
    ToolResult,
)

from minicoder.validation import (
    RunAwareness,
)

from minicoder.tools.registry import (
    ToolRegistry,
)

from minicoder.trace import (
    AgentTrace,
)


@dataclass
class AgentRunResult:
    """
    Result of one MiniCoder task run.

    completed means the agent reached a normal final response.
    It does NOT by itself prove that the programming task is
    correct; external tests/evaluation determine that later.
    """

    completed: bool

    termination_reason: str

    final_answer: str

    steps: int

    tool_calls: int

    tool_failures: int

    repo_changed: bool

    validation_attempted: bool

    validation_passed: bool

    usage: Dict[str, int] = field(
        default_factory=dict
    )

    trace: Optional[
        AgentTrace
    ] = None


class MiniCoderAgent:
    """
    Core autonomous coding loop.
    """

    def __init__(
        self,
        model: ModelClient,
        tools: ToolRegistry,
        config: Optional[
            AgentConfig
        ] = None,
        system_prompt: str = (
            SYSTEM_PROMPT
        ),
        on_event: Optional[
            Callable[[str], None]
        ] = None,
    ) -> None:

        if config is None:
            config = AgentConfig()

        self.model = model

        self.tools = tools

        self.config = config

        self.system_prompt = (
            system_prompt
        )

        self.on_event = on_event

    def run(
        self,
        task: str,
    ) -> AgentRunResult:

        trace = AgentTrace(
            task=task
        )

        context = ConversationContext(
            system_prompt=(
                self.system_prompt
            ),
            user_task=task,
            max_tool_output_chars=(
                self.config
                .max_tool_output_chars
            ),
            max_context_chars=(
                self.config
                .max_context_chars
            ),
        )

        awareness = RunAwareness()

        validation_guard_count = 0

        total_tool_calls = 0

        tool_failures = 0

        total_usage: Dict[
            str,
            int,
        ] = {}

        previous_action = None

        repeated_action_count = 0

        truncation_recovery_count = 0

        for step in range(
            1,
            self.config.max_steps + 1,
        ):

            self._emit(
                "Step {}/{}: asking model".format(
                    step,
                    self.config.max_steps,
                )
            )

            try:
                response = (
                    self.model.complete(
                        messages=(
                            context
                            .build_messages()
                        ),
                        tool_definitions=(
                            self.tools
                            .definitions()
                        ),
                    )
                )

            except ModelError as exc:

                return AgentRunResult(
                    completed=False,
                    termination_reason=(
                        "model_error"
                    ),
                    final_answer=(
                        "Model error: {}".format(
                            str(exc)
                        )
                    ),
                    steps=step,
                    tool_calls=(
                        total_tool_calls
                    ),
                    tool_failures=(
                        tool_failures
                    ),
                    repo_changed=(
                        awareness.repo_changed
                    ),
                    validation_attempted=(
                        awareness.validation_attempted
                    ),
                    validation_passed=(
                        awareness.current_revision_validated
                    ),
                    usage=total_usage,
                    trace=trace,
                )

            self._merge_usage(
                total_usage,
                response.usage,
            )

            self._emit_model_status(
                response.finish_reason,
                response.usage,
                len(
                    response.tool_calls
                ),
            )

            trace.record_model_response(
                step=step,
                finish_reason=(
                    response.finish_reason
                ),
                tool_call_count=len(
                    response.tool_calls
                ),
                usage=response.usage,
            )

            context.add_assistant(
                response.assistant_message
            )

            if not response.has_tool_calls:

                final_answer = (
                    response.content
                    or ""
                ).strip()

                if (
                    response.finish_reason
                    == "length"
                ):

                    if (
                        truncation_recovery_count
                        < self.config
                        .truncation_recovery_limit
                    ):

                        truncation_recovery_count += 1

                        trace.record_control_event(
                            step=step,
                            event_name=(
                                "truncation_recovery"
                            ),
                            metadata={
                                "recovery_count": (
                                    truncation_recovery_count
                                ),
                                "finish_reason": (
                                    response.finish_reason
                                ),
                            },
                        )

                        context.add_user(
                            TRUNCATION_RECOVERY
                        )

                        self._emit(
                            "Output truncated with no tool "
                            "calls; recovery {}/{}.".format(
                                truncation_recovery_count,
                                self.config
                                .truncation_recovery_limit,
                            )
                        )

                        continue

                    return AgentRunResult(
                        completed=False,
                        termination_reason=(
                            "model_output_truncated"
                        ),
                        final_answer=(
                            final_answer
                        ),
                        steps=step,
                        tool_calls=(
                            total_tool_calls
                        ),
                        tool_failures=(
                            tool_failures
                        ),
                        repo_changed=(
                            awareness.repo_changed
                        ),
                        validation_attempted=(
                            awareness.validation_attempted
                        ),
                        validation_passed=(
                            awareness.current_revision_validated
                        ),
                        usage=total_usage,
                        trace=trace,
                    )

                if not final_answer:

                    return AgentRunResult(
                        completed=False,
                        termination_reason=(
                            "empty_final_response"
                        ),
                        final_answer="",
                        steps=step,
                        tool_calls=(
                            total_tool_calls
                        ),
                        tool_failures=(
                            tool_failures
                        ),
                        repo_changed=(
                            awareness.repo_changed
                        ),
                        validation_attempted=(
                            awareness.validation_attempted
                        ),
                        validation_passed=(
                            awareness.current_revision_validated
                        ),
                        usage=total_usage,
                        trace=trace,
                    )

                needs_validation = (
                    self.config
                    .require_validation_after_change
                    and awareness.needs_validation
                )

                if (
                    needs_validation
                    and validation_guard_count
                    < self.config.validation_guard_limit
                ):

                    validation_guard_count += 1

                    trace.record_control_event(
                        step=step,
                        event_name=(
                            "validation_guard"
                        ),
                        metadata={
                            "guard_count": (
                                validation_guard_count
                            ),
                            "change_revision": (
                                awareness
                                .change_revision
                            ),
                        },
                    )

                    context.add_user(
                        VALIDATION_REMINDER
                    )

                    self._emit(
                        (
                            "Validation guard: "
                            "current repository changes "
                            "have not been successfully "
                            "validated."
                        )
                    )

                    continue

                termination_reason = (
                    "completed"
                )

                if needs_validation:
                    termination_reason = (
                        "completed_unvalidated"
                    )

                self._emit(
                    "MiniCoder produced "
                    "a final response."
                )

                return AgentRunResult(
                    completed=True,
                    termination_reason=(
                        termination_reason
                    ),
                    final_answer=(
                        final_answer
                    ),
                    steps=step,
                    tool_calls=(
                        total_tool_calls
                    ),
                    tool_failures=(
                        tool_failures
                    ),
                    repo_changed=(
                        awareness.repo_changed
                    ),
                    validation_attempted=(
                        awareness.validation_attempted
                    ),
                    validation_passed=(
                        awareness.current_revision_validated
                    ),
                    usage=total_usage,
                    trace=trace,
                )

            for tool_call in (
                response.tool_calls
            ):

                total_tool_calls += 1

                self._emit(
                    self._describe_tool_call(
                        tool_call
                    )
                )

                trace.record_tool_call(
                    step=step,
                    tool_call_id=(
                        tool_call.id
                    ),
                    tool_name=(
                        tool_call.name
                    ),
                    arguments=(
                        tool_call.arguments
                    ),
                )

                if not tool_call.is_valid:

                    result = ToolResult(
                        ok=False,
                        output=(
                            "Tool call error for "
                            "{!r}: {}"
                        ).format(
                            tool_call.name,
                            tool_call.parse_error,
                        ),
                        metadata={
                            "error_type": (
                                "invalid_tool_json"
                            ),
                            "tool_name": (
                                tool_call.name
                            ),
                        },
                    )

                else:

                    fingerprint = (
                        self._fingerprint(
                            tool_call
                        )
                    )

                    if (
                        fingerprint
                        == previous_action
                    ):
                        repeated_action_count += 1
                    else:
                        previous_action = (
                            fingerprint
                        )
                        repeated_action_count = 1

                    if (
                        repeated_action_count
                        > self.config
                        .repeated_action_limit
                    ):

                        result = ToolResult(
                            ok=False,
                            output=(
                                "Repeated-action guard: "
                                "the same tool call has "
                                "been requested too many "
                                "times consecutively. "
                                "Inspect the previous "
                                "observation and choose "
                                "a different action."
                            ),
                            metadata={
                                "error_type": (
                                    "repeated_action"
                                ),
                                "tool_name": (
                                    tool_call.name
                                ),
                            },
                        )

                    else:

                        result = (
                            self.tools.execute(
                                tool_call.name,
                                tool_call.arguments,
                            )
                        )

                if not result.ok:
                    tool_failures += 1

                awareness.record_tool_result(
                    tool_name=(
                        tool_call.name
                    ),
                    arguments=(
                        tool_call.arguments
                    ),
                    result=result,
                )

                trace.record_tool_result(
                    step=step,
                    tool_call_id=(
                        tool_call.id
                    ),
                    tool_name=(
                        tool_call.name
                    ),
                    ok=result.ok,
                    output=result.output,
                    metadata=result.metadata,
                )

                context.add_tool_result(
                    tool_call.id,
                    result.output,
                )

                self._emit_tool_result(
                    tool_call,
                    result,
                )

        return AgentRunResult(
            completed=False,
            termination_reason=(
                "max_steps"
            ),
            final_answer=(
                "MiniCoder stopped after reaching "
                "the maximum number of model steps."
            ),
            steps=(
                self.config.max_steps
            ),
            tool_calls=(
                total_tool_calls
            ),
            tool_failures=(
                tool_failures
            ),
            repo_changed=(
                awareness.repo_changed
            ),
            validation_attempted=(
                awareness.validation_attempted
            ),
            validation_passed=(
                awareness.current_revision_validated
            ),
            usage=total_usage,
            trace=trace,
        )

    def _fingerprint(
        self,
        tool_call: ToolCall,
    ) -> str:

        try:
            arguments = json.dumps(
                tool_call.arguments,
                sort_keys=True,
                ensure_ascii=False,
                separators=(
                    ",",
                    ":",
                ),
            )
        except (
            TypeError,
            ValueError,
        ):
            arguments = repr(
                tool_call.arguments
            )

        return "{}:{}".format(
            tool_call.name,
            arguments,
        )

    def _describe_tool_call(
        self,
        tool_call: ToolCall,
    ) -> str:

        name = tool_call.name

        arguments = (
            tool_call.arguments
        )

        if (
            name == "run_command"
            and isinstance(
                arguments.get(
                    "command"
                ),
                list,
            )
        ):

            command = " ".join(
                shlex.quote(str(part))
                for part
                in arguments["command"]
            )

            return "  -> run_command: {}".format(
                command
            )

        path = arguments.get(
            "path"
        )

        if isinstance(
            path,
            str,
        ):
            return "  -> {}: {}".format(
                name,
                path,
            )

        return "  -> {}".format(
            name
        )

    def _emit_tool_result(
        self,
        tool_call: ToolCall,
        result: ToolResult,
    ) -> None:

        status = (
            "ok"
            if result.ok
            else "failed"
        )

        self._emit(
            "  <- {}: {}".format(
                tool_call.name,
                status,
            )
        )

        if (
            tool_call.name
            == "run_command"
        ):

            visible_output = (
                result.output
            )

            if len(
                visible_output
            ) > 2000:

                visible_output = (
                    visible_output[-2000:]
                )

                visible_output = (
                    "... <display truncated> ...\n"
                    + visible_output
                )

            self._emit(
                visible_output
            )

    def _emit_model_status(
        self,
        finish_reason: str,
        usage: Dict[str, Any],
        tool_call_count: int,
    ) -> None:

        reasoning_tokens = (
            usage.get(
                "reasoning_tokens"
            )
        )

        details = usage.get(
            "completion_tokens_details"
        )

        if (
            reasoning_tokens is None
            and isinstance(
                details,
                dict,
            )
        ):
            reasoning_tokens = (
                details.get(
                    "reasoning_tokens"
                )
            )

        parts = [
            "finish_reason={}".format(
                finish_reason
            ),
            "tool_calls={}".format(
                tool_call_count
            ),
        ]

        if isinstance(
            reasoning_tokens,
            int,
        ):
            parts.append(
                "reasoning_tokens={}".format(
                    reasoning_tokens
                )
            )

        completion_tokens = usage.get(
            "completion_tokens"
        )

        if isinstance(
            completion_tokens,
            int,
        ):
            parts.append(
                "completion_tokens={}".format(
                    completion_tokens
                )
            )

        self._emit(
            "  model: {}".format(
                ", ".join(parts)
            )
        )

    def _merge_usage(
        self,
        total: Dict[str, int],
        current: Dict[str, Any],
    ) -> None:

        for key, value in (
            current.items()
        ):

            if isinstance(
                value,
                int,
            ):
                total[key] = (
                    total.get(
                        key,
                        0,
                    )
                    + value
                )

    def _emit(
        self,
        message: str,
    ) -> None:

        if self.on_event is not None:

            self.on_event(
                message
            )