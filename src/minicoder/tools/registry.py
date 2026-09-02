from __future__ import annotations

import inspect

from typing import Any, Dict, List, Optional

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
    Workspace,
)

from minicoder.tools.command import (
    RunCommandTool,
)

from minicoder.tools.filesystem import (
    ListFilesTool,
    ReadFileTool,
    WriteFileTool,
)

from minicoder.tools.patch import (
    ApplyPatchTool,
)

from minicoder.tools.search import (
    SearchCodeTool,
)


class ToolRegistry:
    """
    Stores MiniCoder tools and provides one controlled execution
    entry point for model-requested tool calls.
    """

    def __init__(
        self,
        tools: Optional[List[BaseTool]] = None,
    ) -> None:

        self._tools: Dict[str, BaseTool] = {}

        if tools is not None:

            for tool in tools:
                self.register(tool)

    def register(
        self,
        tool: BaseTool,
    ) -> None:
        """
        Register one tool by its public model-facing name.
        """

        if not isinstance(
            tool,
            BaseTool,
        ):
            raise TypeError(
                "tool must be an instance of BaseTool."
            )

        name = tool.name

        if not isinstance(
            name,
            str,
        ) or not name:

            raise ValueError(
                "Tool name must be a non-empty string."
            )

        if name in self._tools:
            raise ValueError(
                "Tool is already registered: {}".format(
                    name
                )
            )

        self._tools[name] = tool

    def get(
        self,
        name: str,
    ) -> Optional[BaseTool]:
        """
        Return a registered tool, or None when it does not exist.
        """

        return self._tools.get(
            name
        )

    def names(
        self,
    ) -> List[str]:
        """
        Return registered tool names in stable sorted order.
        """

        return sorted(
            self._tools.keys()
        )

    def definitions(
        self,
    ) -> List[Dict[str, Any]]:
        """
        Return model-facing tool definitions.

        model/client.py will later convert these generic definitions
        into the exact format expected by the selected model API.
        """

        return [
            self._tools[name].definition()
            for name in self.names()
        ]

    def execute(
        self,
        name: str,
        arguments: Dict[str, Any],
    ) -> ToolResult:
        """
        Execute one tool call requested by the model.

        Expected execution problems are converted into ToolResult
        observations rather than raised to the Agent loop.
        """

        if not isinstance(
            name,
            str,
        ) or not name:

            return ToolResult(
                ok=False,
                output=(
                    "Tool call error: tool name must be "
                    "a non-empty string."
                ),
                metadata={
                    "error_type": "invalid_tool_name",
                },
            )

        tool = self.get(
            name
        )

        if tool is None:

            available = ", ".join(
                self.names()
            )

            return ToolResult(
                ok=False,
                output=(
                    "Tool call error: unknown tool {!r}. "
                    "Available tools: {}.".format(
                        name,
                        available,
                    )
                ),
                metadata={
                    "error_type": "unknown_tool",
                    "tool_name": name,
                },
            )

        if not isinstance(
            arguments,
            dict,
        ):

            return ToolResult(
                ok=False,
                output=(
                    "Tool call error: arguments for {!r} "
                    "must be a JSON object.".format(
                        name
                    )
                ),
                metadata={
                    "error_type": "invalid_arguments",
                    "tool_name": name,
                },
            )

        invalid_keys = [
            key
            for key in arguments.keys()
            if not isinstance(
                key,
                str,
            )
        ]

        if invalid_keys:

            return ToolResult(
                ok=False,
                output=(
                    "Tool call error: all argument names "
                    "for {!r} must be strings.".format(
                        name
                    )
                ),
                metadata={
                    "error_type": "invalid_arguments",
                    "tool_name": name,
                },
            )

        argument_error = self._validate_arguments(
            tool=tool,
            arguments=arguments,
        )

        if argument_error is not None:

            return ToolResult(
                ok=False,
                output=(
                    "Tool call error for {!r}: {}".format(
                        name,
                        argument_error,
                    )
                ),
                metadata={
                    "error_type": "invalid_arguments",
                    "tool_name": name,
                },
            )

        try:
            return tool.run(
                **arguments
            )

        except ToolError as exc:

            return ToolResult(
                ok=False,
                output=(
                    "Tool error from {!r}: {}".format(
                        name,
                        str(exc),
                    )
                ),
                metadata={
                    "error_type": "tool_error",
                    "tool_name": name,
                },
            )

        except Exception as exc:
            """
            A tool implementation bug should not destroy the entire
            conversation. We expose the exception type and message,
            but not a full traceback to the model.
            """

            return ToolResult(
                ok=False,
                output=(
                    "Unexpected failure in tool {!r}: "
                    "{}: {}".format(
                        name,
                        type(exc).__name__,
                        str(exc),
                    )
                ),
                metadata={
                    "error_type": "internal_tool_error",
                    "tool_name": name,
                    "exception_type": (
                        type(exc).__name__
                    ),
                },
            )

    def _validate_arguments(
        self,
        tool: BaseTool,
        arguments: Dict[str, Any],
    ) -> Optional[str]:
        """
        Validate argument names and required parameters using the
        actual Python run() signature before execution.

        JSON-schema validation will still be useful to the model,
        but this local check is the final execution boundary.
        """

        try:
            signature = inspect.signature(
                tool.run
            )

            signature.bind(
                **arguments
            )

        except TypeError as exc:
            return str(exc)

        return None


def create_default_registry(
    workspace: Workspace,
    command_timeout_sec: float = 30.0,
    max_command_output_chars: int = 12000,
    include_apply_patch: bool = True,
) -> ToolRegistry:
    """
    Construct the standard MiniCoder tool set for one workspace.

    include_apply_patch=False is used by the no_apply_patch ablation.
    """

    tools = [
        ListFilesTool(
            workspace
        ),
        ReadFileTool(
            workspace
        ),
        SearchCodeTool(
            workspace
        ),
        WriteFileTool(
            workspace
        ),
    ]

    if include_apply_patch:
        tools.append(
            ApplyPatchTool(
                workspace
            )
        )

    tools.append(
        RunCommandTool(
            workspace,
            timeout_sec=command_timeout_sec,
            max_output_chars=max_command_output_chars,
        )
    )

    return ToolRegistry(
        tools
    )