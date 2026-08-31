from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


class TextIndex:
    """JSON-backed line index.

    The skeleton supports empty stats/search only. Implement indexing.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._files: Dict[str, List[str]] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            self._files = {}
            return
        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        files = data.get("files", {})
        if not isinstance(files, dict):
            raise ValueError("files must be an object")
        self._files = {
            str(key): [str(line) for line in value]
            for key, value in files.items()
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, Any] = {"files": self._files}
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

    def indexed_files(self) -> int:
        return len(self._files)

    def total_lines(self) -> int:
        return sum(len(lines) for lines in self._files.values())

    def search(self, query: str) -> List[str]:
        needle = query.strip().lower()
        if not needle:
            raise ValueError("query must not be empty")
        hits: List[str] = []
        for lines in self._files.values():
            for line in lines:
                if needle in line.lower():
                    hits.append(line)
        return hits
