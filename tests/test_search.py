from pathlib import Path

import pytest

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.search import (
    SearchCodeTool,
)


def test_search_finds_matches(
    tmp_path: Path,
) -> None:

    src = tmp_path / "src"
    src.mkdir()

    (src / "models.py").write_text(
        "class Task:\n"
        "    pass\n",
        encoding="utf-8",
    )

    (src / "service.py").write_text(
        "from .models import Task\n\n"
        "def create_task():\n"
        "    return Task()\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = SearchCodeTool(
        workspace
    )

    result = tool.run(
        query="Task",
        path="src",
    )

    assert result.ok

    assert (
        "src/models.py:1:class Task:"
        in result.output
    )

    assert (
        "src/service.py:1:"
        in result.output
    )

    assert (
        result.metadata["match_count"]
        == 3
    )


def test_search_can_ignore_case(
    tmp_path: Path,
) -> None:

    target = (
        tmp_path / "example.py"
    )

    target.write_text(
        "Hello World\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = SearchCodeTool(
        workspace
    )

    result = tool.run(
        query="hello",
        case_sensitive=False,
    )

    assert result.ok
    assert "Hello World" in result.output


def test_search_no_matches(
    tmp_path: Path,
) -> None:

    (
        tmp_path / "main.py"
    ).write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = SearchCodeTool(
        workspace
    )

    result = tool.run(
        query="does_not_exist",
    )

    assert result.ok

    assert (
        "No matches found"
        in result.output
    )

    assert (
        result.metadata["match_count"]
        == 0
    )


def test_search_rejects_empty_query(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = SearchCodeTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="must not be empty",
    ):
        tool.run(
            query=""
        )


def test_search_does_not_leave_workspace(
    tmp_path: Path,
) -> None:

    workspace_root = (
        tmp_path / "workspace"
    )

    workspace_root.mkdir()

    outside = (
        tmp_path / "secret.py"
    )

    outside.write_text(
        "SECRET_VALUE = 123\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        workspace_root
    )

    tool = SearchCodeTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        tool.run(
            query="SECRET_VALUE",
            path="../secret.py",
        )


def test_search_skips_binary_file(
    tmp_path: Path,
) -> None:

    (
        tmp_path / "binary.bin"
    ).write_bytes(
        b"\xff\xfe\x00\x00"
    )

    (
        tmp_path / "main.py"
    ).write_text(
        "TARGET = True\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = SearchCodeTool(
        workspace
    )

    result = tool.run(
        query="TARGET"
    )

    assert result.ok
    assert "main.py" in result.output

    assert (
        result.metadata["skipped_files"]
        >= 1
    )