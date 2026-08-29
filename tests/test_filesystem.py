from __future__ import annotations

import sys

from pathlib import Path

import pytest

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.filesystem import (
    ListFilesTool,
    ReadFileTool,
    WriteFileTool,
)


def test_workspace_resolves_normal_path(
    tmp_path: Path,
) -> None:

    source = (
        tmp_path / "src"
    )

    source.mkdir()

    file_path = (
        source / "main.py"
    )

    file_path.write_text(
        "print('hello')\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    resolved = workspace.resolve(
        "src/main.py",
        must_exist=True,
    )

    assert resolved == (
        file_path.resolve()
    )


def test_workspace_rejects_parent_escape(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        workspace.resolve(
            "../secret.txt"
        )


@pytest.mark.skipif(
    sys.platform == "win32",
    reason=(
        "Symlink creation may require "
        "special privileges on Windows."
    ),
)
def test_workspace_rejects_symlink_escape(
    tmp_path: Path,
) -> None:

    workspace_root = (
        tmp_path / "workspace"
    )

    outside = (
        tmp_path / "outside"
    )

    workspace_root.mkdir()
    outside.mkdir()

    secret = (
        outside / "secret.txt"
    )

    secret.write_text(
        "private",
        encoding="utf-8",
    )

    link = (
        workspace_root / "external"
    )

    link.symlink_to(
        outside,
        target_is_directory=True,
    )

    workspace = Workspace(
        workspace_root
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        workspace.resolve(
            "external/secret.txt",
            must_exist=True,
        )


def test_list_files_shows_repository_structure(
    tmp_path: Path,
) -> None:

    (
        tmp_path
        / "src"
    ).mkdir()

    (
        tmp_path
        / "tests"
    ).mkdir()

    (
        tmp_path
        / "src"
        / "app.py"
    ).write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    (
        tmp_path
        / "tests"
        / "test_app.py"
    ).write_text(
        "def test_app(): pass\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ListFilesTool(
        workspace
    )

    result = tool.run(
        path=".",
        max_depth=2,
    )

    assert result.ok

    assert "src/" in result.output
    assert "src/app.py" in result.output

    assert "tests/" in result.output
    assert (
        "tests/test_app.py"
        in result.output
    )


def test_read_file_supports_line_ranges(
    tmp_path: Path,
) -> None:

    source = (
        tmp_path / "example.py"
    )

    source.write_text(
        "line one\n"
        "line two\n"
        "line three\n"
        "line four\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ReadFileTool(
        workspace
    )

    result = tool.run(
        path="example.py",
        start_line=2,
        end_line=3,
    )

    assert result.ok

    assert (
        "2 | line two"
        in result.output
    )

    assert (
        "3 | line three"
        in result.output
    )

    assert (
        "line one"
        not in result.output
    )

    assert (
        "line four"
        not in result.output
    )


def test_write_file_creates_new_file(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = WriteFileTool(
        workspace
    )

    result = tool.run(
        path="src/new_module.py",
        content=(
            "def hello():\n"
            "    return 'hello'\n"
        ),
    )

    created = (
        tmp_path
        / "src"
        / "new_module.py"
    )

    assert result.ok

    assert created.exists()

    assert created.read_text(
        encoding="utf-8"
    ) == (
        "def hello():\n"
        "    return 'hello'\n"
    )


def test_write_file_can_replace_existing_file(
    tmp_path: Path,
) -> None:

    target = (
        tmp_path / "config.py"
    )

    target.write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = WriteFileTool(
        workspace
    )

    result = tool.run(
        path="config.py",
        content="VALUE = 2\n",
    )

    assert result.ok

    assert target.read_text(
        encoding="utf-8"
    ) == "VALUE = 2\n"

    assert (
        result.metadata[
            "created"
        ]
        is False
    )


def test_write_file_cannot_escape_workspace(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = WriteFileTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        tool.run(
            path="../escape.py",
            content="bad = True\n",
        )

    assert not (
        tmp_path.parent
        / "escape.py"
    ).exists()