from pathlib import Path

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
    Workspace,
)

from minicoder.tools.registry import (
    ToolRegistry,
    create_default_registry,
)


class EchoTool(BaseTool):

    name = "echo"

    description = "Echo one text value."

    input_schema = {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
            },
        },
        "required": [
            "text",
        ],
        "additionalProperties": False,
    }

    def run(
        self,
        text: str,
    ) -> ToolResult:

        return ToolResult(
            ok=True,
            output=text,
        )


class FailingTool(BaseTool):

    name = "failing"

    description = "Always raises ToolError."

    input_schema = {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    }

    def run(
        self,
    ) -> ToolResult:

        raise ToolError(
            "expected failure"
        )


class BrokenTool(BaseTool):

    name = "broken"

    description = "Raises an unexpected exception."

    input_schema = {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    }

    def run(
        self,
    ) -> ToolResult:

        raise RuntimeError(
            "implementation bug"
        )


def test_registry_executes_registered_tool(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            EchoTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "echo",
        {
            "text": "hello",
        },
    )

    assert result.ok

    assert result.output == "hello"


def test_registry_returns_sorted_names(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry()

    registry.register(
        EchoTool(
            workspace
        )
    )

    assert registry.names() == [
        "echo"
    ]


def test_registry_rejects_duplicate_tool(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry()

    registry.register(
        EchoTool(
            workspace
        )
    )

    try:
        registry.register(
            EchoTool(
                workspace
            )
        )

    except ValueError as exc:

        assert (
            "already registered"
            in str(exc)
        )

    else:

        raise AssertionError(
            "Expected duplicate tool registration "
            "to fail."
        )


def test_registry_reports_unknown_tool(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            EchoTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "does_not_exist",
        {},
    )

    assert result.ok is False

    assert (
        result.metadata["error_type"]
        == "unknown_tool"
    )

    assert (
        "unknown tool"
        in result.output.lower()
    )


def test_registry_rejects_missing_argument(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            EchoTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "echo",
        {},
    )

    assert result.ok is False

    assert (
        result.metadata["error_type"]
        == "invalid_arguments"
    )


def test_registry_rejects_extra_argument(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            EchoTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "echo",
        {
            "text": "hello",
            "unexpected": True,
        },
    )

    assert result.ok is False

    assert (
        result.metadata["error_type"]
        == "invalid_arguments"
    )


def test_registry_converts_tool_error_to_result(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            FailingTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "failing",
        {},
    )

    assert result.ok is False

    assert (
        result.metadata["error_type"]
        == "tool_error"
    )

    assert (
        "expected failure"
        in result.output
    )


def test_registry_converts_unexpected_exception(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            BrokenTool(
                workspace
            )
        ]
    )

    result = registry.execute(
        "broken",
        {},
    )

    assert result.ok is False

    assert (
        result.metadata["error_type"]
        == "internal_tool_error"
    )

    assert (
        result.metadata["exception_type"]
        == "RuntimeError"
    )

    assert (
        "implementation bug"
        in result.output
    )


def test_registry_returns_tool_definitions(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = ToolRegistry(
        [
            EchoTool(
                workspace
            )
        ]
    )

    definitions = (
        registry.definitions()
    )

    assert len(
        definitions
    ) == 1

    assert (
        definitions[0]["name"]
        == "echo"
    )

    assert (
        definitions[0]["parameters"]
        == EchoTool.input_schema
    )


def test_default_registry_contains_all_tools(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    registry = (
        create_default_registry(
            workspace
        )
    )

    assert registry.names() == [
        "apply_patch",
        "list_files",
        "read_file",
        "run_command",
        "search_code",
        "write_file",
    ]