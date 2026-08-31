from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class FrequencyStore:
    """JSON-backed word frequency store.

    The skeleton only supports an empty store. Implement indexing and
    query helpers as described in PROBLEM.txt.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._counts: dict[str, int] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            self._counts = {}
            return

        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)

        if not isinstance(data, dict):
            raise ValueError("store root must be an object")

        counts = data.get("counts", {})
        if not isinstance(counts, dict):
            raise ValueError("counts must be an object")

        self._counts = {
            str(key).lower(): int(value)
            for key, value in counts.items()
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {"counts": dict(self._counts)}
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

    def total_tokens(self) -> int:
        return sum(self._counts.values())

    def unique_words(self) -> int:
        return len(self._counts)

    def count(self, word: str) -> int:
        return self._counts.get(word.strip().lower(), 0)

    def top(self, limit: int = 10) -> list[tuple[str, int]]:
        if limit < 1:
            raise ValueError("limit must be positive")
        ranked = sorted(
            self._counts.items(),
            key=lambda item: (-item[1], item[0]),
        )
        return ranked[:limit]
