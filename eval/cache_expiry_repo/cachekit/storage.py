from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional


class JsonStorage:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"entries": {}}

        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)

        if not isinstance(data, dict):
            raise ValueError("storage root must be an object")

        entries = data.get("entries", {})
        if not isinstance(entries, dict):
            raise ValueError("entries must be an object")

        return {"entries": entries}

    def save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
