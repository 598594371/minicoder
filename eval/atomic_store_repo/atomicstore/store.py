from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class JsonStore:
    """Naive JSON store that overwrites the destination in place."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Any:
        if not self.path.exists():
            return {}
        with self.path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def save(self, data: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Intentionally non-atomic: a crash mid-write can corrupt the file.
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
