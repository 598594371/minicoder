from pathlib import Path

import pytest

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.patch import (
    ApplyPatchTool,
)


def test_apply_patch_replaces_exact_text(
    tmp_path: Path,
) -> None:

    target = tmp_path / "math_utils.py"

    target.write_text(
        "def mean(values):\n"
        "    items = list(values)\n"
        "    return sum(items) / len(items)\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ApplyPatchTool(
        workspace
    )

    result = tool.run(
        path="math_utils.py",
        old_text=(
            "    items = list(values)\n"
            "    return sum(items) / len(items)\n"
        ),
        new_text=(
            "    items = list(values)\n"
            "    if not items:\n"
            "        return 0.0\n"
            "    return sum(items) / len(items)\n"
        ),
    )

    assert result.ok

    content = target.read_text(
        encoding="utf-8"
    )

    assert "if not items:" in content
    assert "return 0.0" in content


def test_apply_patch_rejects_missing_old_text(
    tmp_path: Path,
) -> None:

    target = tmp_path / "app.py"

    target.write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ApplyPatchTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="not found",
    ):
        tool.run(
            path="app.py",
            old_text="VALUE = 2\n",
            new_text="VALUE = 3\n",
        )


def test_apply_patch_rejects_ambiguous_match(
    tmp_path: Path,
) -> None:

    target = tmp_path / "app.py"

    target.write_text(
        "VALUE = 1\n"
        "VALUE = 1\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ApplyPatchTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="occurs 2 times",
    ):
        tool.run(
            path="app.py",
            old_text="VALUE = 1\n",
            new_text="VALUE = 2\n",
        )


def test_apply_patch_rejects_empty_old_text(
    tmp_path: Path,
) -> None:

    target = tmp_path / "app.py"

    target.write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ApplyPatchTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="must not be empty",
    ):
        tool.run(
            path="app.py",
            old_text="",
            new_text="VALUE = 2\n",
        )


def test_apply_patch_can_delete_text(
    tmp_path: Path,
) -> None:

    target = tmp_path / "app.py"

    target.write_text(
        "VALUE = 1\n"
        "DEBUG = True\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = ApplyPatchTool(
        workspace
    )

    result = tool.run(
        path="app.py",
        old_text="DEBUG = True\n",
        new_text="",
    )

    assert result.ok

    assert target.read_text(
        encoding="utf-8"
    ) == "VALUE = 1\n"


def test_apply_patch_cannot_escape_workspace(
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
        "SECRET = True\n",
        encoding="utf-8",
    )

    workspace = Workspace(
        workspace_root
    )

    tool = ApplyPatchTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        tool.run(
            path="../secret.py",
            old_text="SECRET = True\n",
            new_text="SECRET = False\n",
        )

    assert outside.read_text(
        encoding="utf-8"
    ) == "SECRET = True\n"