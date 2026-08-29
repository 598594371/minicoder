from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar


class ToolError(RuntimeError):
    """
    A recoverable tool execution error.

    ToolError should normally be converted into an observation
    and returned to the language model instead of crashing
    the whole agent.
    """


@dataclass
class ToolResult:
    """
    Provider-independent result returned by a local tool.
    """

    ok: bool
    output: str

    metadata: dict[str, Any] = field(
        default_factory=dict
    )


class Workspace:
    """
    Restricts file operations to a single repository root.
    """

    def __init__(
        self,
        root: str | Path,
    ) -> None:

        root_path = Path(root).expanduser()

        try:
            resolved_root = root_path.resolve(
                strict=True
            )
        except (
            FileNotFoundError,
            OSError,
            RuntimeError,
        ) as exc:
            raise ToolError(
                f"Workspace does not exist: {root}"
            ) from exc

        if not resolved_root.is_dir():
            raise ToolError(
                f"Workspace is not a directory: "
                f"{resolved_root}"
            )

        self.root = resolved_root

    def resolve(
        self,
        user_path: str | Path,
        *,
        must_exist: bool = False,
    ) -> Path:
        """
        Resolve a model-provided path while ensuring it stays
        inside the workspace.

        This also protects against:
        - ../ traversal
        - absolute paths outside the workspace
        - existing symlinks pointing outside the workspace
        """

        raw_path = Path(
            user_path
        ).expanduser()

        if raw_path.is_absolute():
            candidate = raw_path
        else:
            candidate = (
                self.root / raw_path
            )

        try:
            # Always resolve without strict first so
            # workspace escape is detected even when the
            # target path does not exist on disk.
            resolved = candidate.resolve(
                strict=False
            )
        except (
            OSError,
            RuntimeError,
        ) as exc:
            raise ToolError(
                f"Could not resolve path: "
                f"{user_path}"
            ) from exc

        try:
            resolved.relative_to(
                self.root
            )
        except ValueError as exc:
            raise ToolError(
                "Path escapes repository workspace: "
                f"{user_path}"
            ) from exc

        if must_exist and not resolved.exists():
            raise ToolError(
                f"Path does not exist: {user_path}"
            )

        return resolved

    def relative_path(
        self,
        path: str | Path,
    ) -> str:
        """
        Return a normalized POSIX-style path relative
        to the workspace root.
        """

        resolved = Path(
            path
        ).resolve()

        try:
            relative = resolved.relative_to(
                self.root
            )
        except ValueError as exc:
            raise ToolError(
                f"Path is outside workspace: {path}"
            ) from exc

        if str(relative) == ".":
            return "."

        return relative.as_posix()


class BaseTool(ABC):
    """
    Provider-independent interface implemented by every
    local MiniCoder tool.
    """

    name: ClassVar[str]

    description: ClassVar[str]

    input_schema: ClassVar[
        dict[str, Any]
    ]

    def __init__(
        self,
        workspace: Workspace,
    ) -> None:

        self.workspace = workspace

    def definition(
        self,
    ) -> dict[str, Any]:
        """
        Return a generic function-tool definition.

        model/client.py will later translate this into
        the exact provider API format when necessary.
        """

        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.input_schema,
        }

    @abstractmethod
    def run(
        self,
        **kwargs: Any,
    ) -> ToolResult:
        raise NotImplementedError