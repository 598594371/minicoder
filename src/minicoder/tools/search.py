from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
)


DEFAULT_IGNORED_DIRECTORIES = {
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


class SearchCodeTool(BaseTool):

    name = "search_code"

    description = (
        "Search for a text string inside repository files. "
        "Returns matching file paths, line numbers, and line contents. "
        "Use this to locate relevant code before reading entire files."
    )

    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Exact text to search for.",
            },
            "path": {
                "type": "string",
                "description": (
                    "File or directory to search, relative "
                    "to the repository root."
                ),
                "default": ".",
            },
            "case_sensitive": {
                "type": "boolean",
                "description": "Whether matching is case-sensitive.",
                "default": True,
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    def __init__(
        self,
        workspace,
        max_results: int = 100,
        max_file_bytes: int = 1_000_000,
    ) -> None:

        super().__init__(workspace)

        self.max_results = max_results
        self.max_file_bytes = max_file_bytes

    def run(
        self,
        query: str,
        path: str = ".",
        case_sensitive: bool = True,
    ) -> ToolResult:

        if not isinstance(query, str):
            raise ToolError(
                "query must be a string."
            )

        if not query:
            raise ToolError(
                "query must not be empty."
            )

        target = self.workspace.resolve(
            path,
            must_exist=True,
        )

        matches: List[str] = []
        searched_files = 0
        skipped_files = 0
        truncated = False

        if target.is_file():
            files = [target]

        elif target.is_dir():
            files = list(
                self._iter_files(target)
            )

        else:
            raise ToolError(
                "Search path is neither a file "
                "nor a directory: {}".format(path)
            )

        search_query = (
            query
            if case_sensitive
            else query.lower()
        )

        for file_path in files:

            if len(matches) >= self.max_results:
                truncated = True
                break

            try:
                if (
                    file_path.stat().st_size
                    > self.max_file_bytes
                ):
                    skipped_files += 1
                    continue

                text = file_path.read_text(
                    encoding="utf-8"
                )

            except UnicodeDecodeError:
                skipped_files += 1
                continue

            except OSError:
                skipped_files += 1
                continue

            searched_files += 1

            relative_path = (
                self.workspace.relative_path(
                    file_path
                )
            )

            for line_number, line in enumerate(
                text.splitlines(),
                start=1,
            ):

                haystack = (
                    line
                    if case_sensitive
                    else line.lower()
                )

                if search_query not in haystack:
                    continue

                matches.append(
                    "{}:{}:{}".format(
                        relative_path,
                        line_number,
                        line.strip(),
                    )
                )

                if (
                    len(matches)
                    >= self.max_results
                ):
                    truncated = True
                    break

        if matches:
            output = "\n".join(matches)
        else:
            output = (
                "No matches found for: {!r}".format(
                    query
                )
            )

        if truncated:
            output += (
                "\n... <search results truncated> ..."
            )

        return ToolResult(
            ok=True,
            output=output,
            metadata={
                "query": query,
                "path": self.workspace.relative_path(
                    target
                ),
                "match_count": len(matches),
                "searched_files": searched_files,
                "skipped_files": skipped_files,
                "truncated": truncated,
            },
        )

    def _iter_files(
        self,
        root: Path,
    ):
        for path in sorted(
            root.rglob("*")
        ):

            if not path.is_file():
                continue

            try:
                relative = path.relative_to(
                    root
                )
            except ValueError:
                continue

            if any(
                part in DEFAULT_IGNORED_DIRECTORIES
                for part in relative.parts
            ):
                continue

            # Do not follow files that resolve outside
            # the workspace through symlinks.
            try:
                self.workspace.resolve(
                    path,
                    must_exist=True,
                )
            except ToolError:
                continue

            yield path