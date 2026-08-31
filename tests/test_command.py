from pathlib import Path
import os
import sys

import pytest

from minicoder.tools.base import (
    ToolError,
    Workspace,
)

from minicoder.tools.command import (
    RunCommandTool,
)


def test_run_command_captures_stdout(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            "print('hello from command')",
        ]
    )

    assert result.ok

    assert (
        "hello from command"
        in result.output
    )

    assert (
        result.metadata["exit_code"]
        == 0
    )

    assert (
        result.metadata["timed_out"]
        is False
    )

    assert (
        result.metadata["error_type"]
        is None
    )


def test_run_command_uses_requested_cwd(
    tmp_path: Path,
) -> None:

    subdirectory = (
        tmp_path / "project"
    )

    subdirectory.mkdir()

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            (
                "from pathlib import Path; "
                "print(Path.cwd().name)"
            ),
        ],
        cwd="project",
    )

    assert result.ok

    assert (
        "project"
        in result.output
    )

    assert (
        result.metadata["cwd"]
        == "project"
    )


def test_run_command_returns_nonzero_exit(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            (
                "import sys; "
                "print('test failed', file=sys.stderr); "
                "sys.exit(3)"
            ),
        ]
    )

    assert result.ok is False

    assert (
        result.metadata["exit_code"]
        == 3
    )

    assert (
        result.metadata["error_type"]
        == "command_failed"
    )

    assert (
        "test failed"
        in result.output
    )

    assert (
        "Command exited with code 3"
        in result.output
    )


def test_run_command_times_out(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace,
        timeout_sec=0.2,
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            (
                "import time; "
                "time.sleep(5)"
            ),
        ]
    )

    assert result.ok is False

    assert (
        result.metadata["timed_out"]
        is True
    )

    assert (
        result.metadata["error_type"]
        == "command_timeout"
    )

    assert (
        "timed out"
        in result.output.lower()
    )


def test_run_command_rejects_empty_command(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="must not be empty",
    ):
        tool.run(
            command=[]
        )


def test_run_command_rejects_plain_shell_string(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="list",
    ):
        tool.run(
            command=(
                "python -m pytest -q"
            )
        )


def test_run_command_rejects_invalid_argument(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="must be a string",
    ):
        tool.run(
            command=[
                sys.executable,
                123,
            ]
        )


def test_run_command_rejects_cwd_escape(
    tmp_path: Path,
) -> None:

    workspace_root = (
        tmp_path / "workspace"
    )

    workspace_root.mkdir()

    workspace = Workspace(
        workspace_root
    )

    tool = RunCommandTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="escapes",
    ):
        tool.run(
            command=[
                sys.executable,
                "-c",
                "print('hello')",
            ],
            cwd="..",
        )


def test_run_command_reports_missing_executable(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    with pytest.raises(
        ToolError,
        match="not found",
    ):
        tool.run(
            command=[
                "minicoder-command-that-does-not-exist"
            ]
        )


def test_run_command_strips_api_keys(
    tmp_path: Path,
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "MINICODER_TEST_API_KEY",
        "super-secret-value",
    )

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            (
                "import os; "
                "print(os.getenv("
                "'MINICODER_TEST_API_KEY'))"
            ),
        ]
    )

    assert result.ok

    assert (
        "super-secret-value"
        not in result.output
    )

    assert (
        "None"
        in result.output
    )


def test_run_command_truncates_large_output(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace,
        max_output_chars=1000,
    )

    result = tool.run(
        command=[
            sys.executable,
            "-c",
            "print('A' * 5000)",
        ]
    )

    assert result.ok

    assert (
        result.metadata["truncated"]
        is True
    )

    assert (
        "<command output truncated>"
        in result.output
    )

    assert len(
        result.output
    ) <= 1000


def test_run_command_accepts_json_encoded_list(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=(
            '["{python}", "-c", '
            '"print(123)"]'
        )
    )

    assert result.ok

    assert "123" in result.output


def test_run_command_expands_python_placeholder(
    tmp_path: Path,
) -> None:

    workspace = Workspace(
        tmp_path
    )

    tool = RunCommandTool(
        workspace
    )

    result = tool.run(
        command=[
            "{python}",
            "-c",
            (
                "import sys; "
                "print(sys.version_info[:2])"
            ),
        ]
    )

    assert result.ok

    assert "(3, 9)" in result.output

def test_run_command_rewrites_ls_on_windows(
    tmp_path: Path,
) -> None:

    if os.name != "nt":
        pytest.skip("Windows-only alias")

    workspace = Workspace(tmp_path)
    (tmp_path / "alpha.txt").write_text("x", encoding="utf-8")
    tool = RunCommandTool(workspace)

    result = tool.run(command=["ls", "."])
    assert result.ok
    assert "alpha.txt" in result.output


def test_run_command_rewrites_rm_on_windows(
    tmp_path: Path,
) -> None:

    if os.name != "nt":
        pytest.skip("Windows-only alias")

    workspace = Workspace(tmp_path)
    target = tmp_path / "gone.txt"
    target.write_text("x", encoding="utf-8")
    tool = RunCommandTool(workspace)

    result = tool.run(command=["rm", "gone.txt"])
    assert result.ok
    assert not target.exists()
