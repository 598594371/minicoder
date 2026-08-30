from __future__ import annotations

import json
import re

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from minicoder.tools.base import ToolResult


_MUTATING_TOOLS = {
    "write_file",
    "apply_patch",
}


def normalize_command_for_inspection(
    command: Any,
) -> List[str]:
    """
    Normalize a run_command argument for inspection only.

    This does not execute anything.
    """

    if isinstance(
        command,
        list,
    ):
        if all(
            isinstance(item, str)
            for item in command
        ):
            return list(command)

        return []

    if isinstance(
        command,
        str,
    ):
        try:
            parsed = json.loads(
                command
            )
        except json.JSONDecodeError:
            return []

        if (
            isinstance(parsed, list)
            and all(
                isinstance(item, str)
                for item in parsed
            )
        ):
            return parsed

    return []


def _program_name(
    value: str,
) -> str:
    """
    Extract a cross-platform executable name.
    """

    name = re.split(
        r"[\\/]",
        value,
    )[-1].lower()

    for suffix in (
        ".exe",
        ".cmd",
        ".bat",
    ):
        if name.endswith(
            suffix
        ):
            name = name[
                :-len(suffix)
            ]

    return name


def is_validation_command(
    command: Any,
) -> bool:
    """
    Return True when a command looks like a test, build,
    lint, type-check, or similar validation command.

    The heuristic is intentionally conservative.
    """

    parts = (
        normalize_command_for_inspection(
            command
        )
    )

    if not parts:
        return False

    lowered = [
        part.lower()
        for part in parts
    ]

    if (
        "--version"
        in lowered
        or "--help"
        in lowered
    ):
        return False

    program = _program_name(
        parts[0]
    )

    if "-m" in lowered:
        module_index = (
            lowered.index("-m")
            + 1
        )

        if (
            module_index
            < len(lowered)
        ):
            module = lowered[
                module_index
            ]

            if module in {
                "pytest",
                "unittest",
                "compileall",
            }:
                return True

    if program in {
        "pytest",
        "py.test",
        "tox",
        "nox",
        "ruff",
        "mypy",
    }:
        return True

    if program in {
        "npm",
        "yarn",
        "pnpm",
        "bun",
    }:
        return any(
            item in {
                "test",
                "lint",
                "build",
                "check",
            }
            for item in lowered[1:]
        )

    if program == "cargo":
        return any(
            item in {
                "test",
                "check",
                "clippy",
                "build",
            }
            for item in lowered[1:]
        )

    if program == "go":
        return any(
            item in {
                "test",
                "vet",
                "build",
            }
            for item in lowered[1:]
        )

    if program in {
        "make",
        "ninja",
    }:
        return any(
            item in {
                "test",
                "check",
                "lint",
                "build",
            }
            for item in lowered[1:]
        )

    if program in {
        "mvn",
        "mvnw",
    }:
        return any(
            item in {
                "test",
                "verify",
                "package",
            }
            for item in lowered[1:]
        )

    if program in {
        "gradle",
        "gradlew",
    }:
        return any(
            item in {
                "test",
                "check",
                "build",
            }
            for item in lowered[1:]
        )

    if program == "dotnet":
        return any(
            item in {
                "test",
                "build",
            }
            for item in lowered[1:]
        )

    return False


@dataclass
class RunAwareness:
    """
    Tracks whether repository modifications have been validated.

    Each successful mutation advances the repository revision.
    A validation only proves the revision that existed when the
    validation command succeeded.
    """

    change_revision: int = 0

    validation_attempted: bool = False

    last_validation_ok: Optional[
        bool
    ] = None

    last_validation_command: List[
        str
    ] = field(
        default_factory=list
    )

    last_successful_validation_revision: Optional[
        int
    ] = None

    def record_tool_result(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        result: ToolResult,
    ) -> None:

        if (
            tool_name
            in _MUTATING_TOOLS
            and result.ok
        ):
            self.change_revision += 1

        if tool_name != "run_command":
            return

        command = arguments.get(
            "command"
        )

        if not is_validation_command(
            command
        ):
            return

        self.validation_attempted = True

        self.last_validation_command = (
            normalize_command_for_inspection(
                command
            )
        )

        self.last_validation_ok = (
            result.ok
        )

        if result.ok:
            self.last_successful_validation_revision = (
                self.change_revision
            )

    @property
    def repo_changed(
        self,
    ) -> bool:
        return (
            self.change_revision
            > 0
        )

    @property
    def current_revision_validated(
        self,
    ) -> bool:

        if not self.repo_changed:
            return False

        return (
            self.last_successful_validation_revision
            == self.change_revision
        )

    @property
    def needs_validation(
        self,
    ) -> bool:
        return (
            self.repo_changed
            and not self.current_revision_validated
        )

    def snapshot(
        self,
    ) -> Dict[str, Any]:
        return {
            "change_revision": (
                self.change_revision
            ),
            "repo_changed": (
                self.repo_changed
            ),
            "validation_attempted": (
                self.validation_attempted
            ),
            "last_validation_ok": (
                self.last_validation_ok
            ),
            "last_validation_command": list(
                self.last_validation_command
            ),
            "current_revision_validated": (
                self.current_revision_validated
            ),
        }