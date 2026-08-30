from minicoder.tools.base import (
    ToolResult,
)

from minicoder.validation import (
    RunAwareness,
    is_validation_command,
)


def ok_result():
    return ToolResult(
        ok=True,
        output="ok",
    )


def failed_result():
    return ToolResult(
        ok=False,
        output="failed",
    )


def test_detects_python_pytest():
    assert is_validation_command(
        [
            "{python}",
            "-m",
            "pytest",
            "-q",
        ]
    )


def test_detects_json_encoded_command():
    assert is_validation_command(
        (
            '["{python}", "-m", '
            '"pytest", "-q"]'
        )
    )


def test_version_command_is_not_validation():
    assert (
        is_validation_command(
            [
                "{python}",
                "--version",
            ]
        )
        is False
    )


def test_successful_validation_marks_current_revision():
    awareness = RunAwareness()

    awareness.record_tool_result(
        "apply_patch",
        {
            "path": "app.py",
        },
        ok_result(),
    )

    assert (
        awareness.current_revision_validated
        is False
    )

    awareness.record_tool_result(
        "run_command",
        {
            "command": [
                "{python}",
                "-m",
                "pytest",
                "-q",
            ],
        },
        ok_result(),
    )

    assert (
        awareness.validation_attempted
        is True
    )

    assert (
        awareness.current_revision_validated
        is True
    )


def test_failed_validation_does_not_validate_revision():
    awareness = RunAwareness()

    awareness.record_tool_result(
        "write_file",
        {
            "path": "app.py",
        },
        ok_result(),
    )

    awareness.record_tool_result(
        "run_command",
        {
            "command": [
                "{python}",
                "-m",
                "pytest",
                "-q",
            ],
        },
        failed_result(),
    )

    assert (
        awareness.validation_attempted
        is True
    )

    assert (
        awareness.current_revision_validated
        is False
    )


def test_edit_after_successful_validation_invalidates_it():
    awareness = RunAwareness()

    awareness.record_tool_result(
        "apply_patch",
        {},
        ok_result(),
    )

    awareness.record_tool_result(
        "run_command",
        {
            "command": [
                "{python}",
                "-m",
                "pytest",
                "-q",
            ],
        },
        ok_result(),
    )

    assert (
        awareness.current_revision_validated
        is True
    )

    awareness.record_tool_result(
        "apply_patch",
        {},
        ok_result(),
    )

    assert (
        awareness.change_revision
        == 2
    )

    assert (
        awareness.current_revision_validated
        is False
    )