from __future__ import annotations

from typing import Any, Dict

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
)


class ApplyPatchTool(BaseTool):

    name = "apply_patch"

    description = (
        "Make a precise edit to an existing UTF-8 text file by "
        "replacing one exact block of text with another. "
        "Use this for small or medium edits to existing files. "
        "The old_text must match exactly once."
    )

    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "Path to an existing file relative to the "
                    "repository root."
                ),
            },
            "old_text": {
                "type": "string",
                "description": (
                    "Exact text currently present in the file. "
                    "It must occur exactly once."
                ),
            },
            "new_text": {
                "type": "string",
                "description": (
                    "Replacement text. It may be empty if the "
                    "goal is to delete the matched block."
                ),
            },
        },
        "required": [
            "path",
            "old_text",
            "new_text",
        ],
        "additionalProperties": False,
    }

    def run(
        self,
        path: str,
        old_text: str,
        new_text: str,
    ) -> ToolResult:

        if not isinstance(old_text, str):
            raise ToolError(
                "old_text must be a string."
            )

        if not isinstance(new_text, str):
            raise ToolError(
                "new_text must be a string."
            )

        if old_text == "":
            raise ToolError(
                "old_text must not be empty."
            )

        file_path = self.workspace.resolve(
            path,
            must_exist=True,
        )

        if not file_path.is_file():
            raise ToolError(
                "Not a file: {}".format(path)
            )

        try:
            original = file_path.read_text(
                encoding="utf-8"
            )
        except UnicodeDecodeError as exc:
            raise ToolError(
                "File is not valid UTF-8 text: {}".format(
                    path
                )
            ) from exc
        except OSError as exc:
            raise ToolError(
                "Could not read file: {}".format(path)
            ) from exc

        match_count = original.count(
            old_text
        )

        if match_count == 0:
            raise ToolError(
                "old_text was not found in {}. "
                "Read the file again and use an exact match.".format(
                    path
                )
            )

        if match_count > 1:
            raise ToolError(
                "old_text occurs {} times in {}. "
                "Provide a larger, unique block of text.".format(
                    match_count,
                    path,
                )
            )

        updated = original.replace(
            old_text,
            new_text,
            1,
        )

        if updated == original:
            raise ToolError(
                "Patch produced no change."
            )

        try:
            file_path.write_text(
                updated,
                encoding="utf-8",
            )
        except OSError as exc:
            raise ToolError(
                "Could not write patched file: {}".format(
                    path
                )
            ) from exc

        relative_path = (
            self.workspace.relative_path(
                file_path
            )
        )

        return ToolResult(
            ok=True,
            output=(
                "Successfully patched {}. "
                "Replaced 1 exact occurrence.".format(
                    relative_path
                )
            ),
            metadata={
                "path": relative_path,
                "old_chars": len(old_text),
                "new_chars": len(new_text),
            },
        )