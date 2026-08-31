from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class JsonStorage:
    """Persist user directory state as a JSON file."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"next_id": 1, "users": []}

        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)

        if not isinstance(data, dict):
            raise ValueError("storage root must be an object")

        return {
            "next_id": int(data.get("next_id", 1)),
            "users": list(data.get("users", [])),
        }

    def save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
