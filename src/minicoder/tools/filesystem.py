from __future__ import annotations

import os

from pathlib import Path
from typing import Any

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
)


DEFAULT_IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        "dist",
        "build",
    }
)


class ListFilesTool(BaseTool):

    name = "list_files"

    description = (
        "List files and directories inside the repository. "
        "Use this to understand the project structure before "
        "reading or modifying code."
    )

    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "Directory path relative to the "
                    "repository root."
                ),
                "default": ".",
            },
            "max_depth": {
                "type": "integer",
                "minimum": 0,
                "maximum": 8,
                "description": (
                    "Maximum number of directory levels "
                    "to descend."
                ),
                "default": 3,
            },
        },
        "required": [],
        "additionalProperties": False,
    }

    def __init__(
        self,
        workspace,
        *,
        max_entries: int = 500,
    ) -> None:

        super().__init__(
            workspace
        )

        self.max_entries = (
            max_entries
        )

    def run(
        self,
        path: str = ".",
        max_depth: int = 3,
    ) -> ToolResult:

        if not isinstance(
            max_depth,
            int,
        ):
            raise ToolError(
                "max_depth must be an integer."
            )

        if not 0 <= max_depth <= 8:
            raise ToolError(
                "max_depth must be between "
                "0 and 8."
            )

        directory = (
            self.workspace.resolve(
                path,
                must_exist=True,
            )
        )

        if not directory.is_dir():
            raise ToolError(
                f"Not a directory: {path}"
            )

        entries: list[str] = []

        truncated = False

        for (
            current_root,
            dirs,
            files,
        ) in os.walk(
            directory,
            followlinks=False,
        ):

            current_path = Path(
                current_root
            )

            relative_current = (
                current_path.relative_to(
                    directory
                )
            )

            depth = (
                0
                if str(
                    relative_current
                ) == "."
                else len(
                    relative_current.parts
                )
            )

            dirs[:] = sorted(
                directory_name
                for directory_name in dirs
                if directory_name
                not in DEFAULT_IGNORED_DIRECTORIES
            )

            files = sorted(
                files
            )

            for directory_name in dirs:

                full_path = (
                    current_path
                    / directory_name
                )

                relative = (
                    self.workspace
                    .relative_path(
                        full_path
                    )
                )

                entries.append(
                    f"{relative}/"
                )

                if (
                    len(entries)
                    >= self.max_entries
                ):
                    truncated = True
                    break

            if truncated:
                break

            for file_name in files:

                full_path = (
                    current_path
                    / file_name
                )

                relative = (
                    self.workspace
                    .relative_path(
                        full_path
                    )
                )

                entries.append(
                    relative
                )

                if (
                    len(entries)
                    >= self.max_entries
                ):
                    truncated = True
                    break

            if truncated:
                break

            if depth >= max_depth:
                dirs[:] = []

        if not entries:

            output = (
                "<empty directory>"
            )

        else:

            output = "\n".join(
                entries
            )

        if truncated:

            output += (
                "\n... <listing truncated> ..."
            )

        return ToolResult(
            ok=True,
            output=output,
            metadata={
                "path": (
                    self.workspace
                    .relative_path(
                        directory
                    )
                ),
                "entry_count": len(
                    entries
                ),
                "truncated": truncated,
            },
        )


class ReadFileTool(BaseTool):

    name = "read_file"

    description = (
        "Read a UTF-8 text file from the repository. "
        "The result includes line numbers. "
        "Use line ranges to avoid loading unnecessary "
        "content into context."
    )

    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "File path relative to the "
                    "repository root."
                ),
            },
            "start_line": {
                "type": "integer",
                "minimum": 1,
                "description": (
                    "First line to read, inclusive."
                ),
                "default": 1,
            },
            "end_line": {
                "type": "integer",
                "minimum": 1,
                "description": (
                    "Last line to read, inclusive. "
                    "If omitted, at most 200 lines "
                    "are returned."
                ),
            },
        },
        "required": [
            "path",
        ],
        "additionalProperties": False,
    }

    def __init__(
        self,
        workspace,
        *,
        max_file_bytes: int = 1_000_000,
        max_lines_per_read: int = 300,
    ) -> None:

        super().__init__(
            workspace
        )

        self.max_file_bytes = (
            max_file_bytes
        )

        self.max_lines_per_read = (
            max_lines_per_read
        )

    def run(
        self,
        path: str,
        start_line: int = 1,
        end_line: int | None = None,
    ) -> ToolResult:

        if start_line < 1:
            raise ToolError(
                "start_line must be >= 1."
            )

        if end_line is None:
            end_line = (
                start_line + 199
            )

        if end_line < start_line:
            raise ToolError(
                "end_line must be greater than "
                "or equal to start_line."
            )

        requested_lines = (
            end_line
            - start_line
            + 1
        )

        if (
            requested_lines
            > self.max_lines_per_read
        ):
            raise ToolError(
                "Requested line range is too large. "
                f"Read at most "
                f"{self.max_lines_per_read} lines "
                "at a time."
            )

        file_path = (
            self.workspace.resolve(
                path,
                must_exist=True,
            )
        )

        if not file_path.is_file():
            raise ToolError(
                f"Not a file: {path}"
            )

        size = (
            file_path.stat().st_size
        )

        if size > self.max_file_bytes:
            raise ToolError(
                "File is too large to read directly: "
                f"{path} ({size} bytes). "
                "Use search_code to locate the "
                "relevant section first."
            )

        try:
            text = (
                file_path.read_text(
                    encoding="utf-8"
                )
            )
        except UnicodeDecodeError as exc:
            raise ToolError(
                "File is not valid UTF-8 text: "
                f"{path}"
            ) from exc
        except OSError as exc:
            raise ToolError(
                f"Could not read file: {path}"
            ) from exc

        lines = (
            text.splitlines()
        )

        relative = (
            self.workspace
            .relative_path(
                file_path
            )
        )

        if not lines:

            return ToolResult(
                ok=True,
                output=(
                    f"{relative} "
                    "(empty file)"
                ),
                metadata={
                    "path": relative,
                    "start_line": 1,
                    "end_line": 0,
                    "total_lines": 0,
                },
            )

        if start_line > len(lines):
            raise ToolError(
                f"start_line {start_line} "
                f"is beyond end of file "
                f"({len(lines)} lines)."
            )

        actual_end = min(
            end_line,
            len(lines),
        )

        selected = lines[
            start_line - 1:
            actual_end
        ]

        line_number_width = len(
            str(actual_end)
        )

        rendered_lines = [
            f"{line_number:>{line_number_width}} | {line}"
            for line_number, line
            in enumerate(
                selected,
                start=start_line,
            )
        ]

        header = (
            f"{relative} "
            f"(lines "
            f"{start_line}-"
            f"{actual_end} "
            f"of {len(lines)})"
        )

        output = (
            header
            + "\n"
            + "\n".join(
                rendered_lines
            )
        )

        return ToolResult(
            ok=True,
            output=output,
            metadata={
                "path": relative,
                "start_line": (
                    start_line
                ),
                "end_line": (
                    actual_end
                ),
                "total_lines": len(
                    lines
                ),
            },
        )


class WriteFileTool(BaseTool):

    name = "write_file"

    description = (
        "Create a new text file or completely replace "
        "the contents of an existing text file. "
        "Use this for new files or intentional full-file "
        "rewrites. Prefer apply_patch for small edits "
        "to existing files."
    )

    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "File path relative to the "
                    "repository root."
                ),
            },
            "content": {
                "type": "string",
                "description": (
                    "Complete UTF-8 text content "
                    "to write."
                ),
            },
            "create_parents": {
                "type": "boolean",
                "description": (
                    "Create missing parent "
                    "directories when necessary."
                ),
                "default": True,
            },
        },
        "required": [
            "path",
            "content",
        ],
        "additionalProperties": False,
    }

    def run(
        self,
        path: str,
        content: str,
        create_parents: bool = True,
    ) -> ToolResult:

        file_path = (
            self.workspace.resolve(
                path,
                must_exist=False,
            )
        )

        if (
            file_path.exists()
            and file_path.is_dir()
        ):
            raise ToolError(
                f"Cannot write file because "
                f"path is a directory: {path}"
            )

        parent = (
            file_path.parent
        )

        if not parent.exists():

            if not create_parents:
                raise ToolError(
                    "Parent directory does not "
                    f"exist: {parent}"
                )

            try:
                parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )
            except OSError as exc:
                raise ToolError(
                    "Could not create parent "
                    f"directories for: {path}"
                ) from exc

        existed_before = (
            file_path.exists()
        )

        try:
            file_path.write_text(
                content,
                encoding="utf-8",
            )
        except OSError as exc:
            raise ToolError(
                f"Could not write file: {path}"
            ) from exc

        relative = (
            self.workspace
            .relative_path(
                file_path
            )
        )

        action = (
            "updated"
            if existed_before
            else "created"
        )

        return ToolResult(
            ok=True,
            output=(
                f"Successfully {action} "
                f"{relative} "
                f"({len(content.encode('utf-8'))} bytes)."
            ),
            metadata={
                "path": relative,
                "created": (
                    not existed_before
                ),
                "bytes_written": len(
                    content.encode(
                        "utf-8"
                    )
                ),
            },
        )