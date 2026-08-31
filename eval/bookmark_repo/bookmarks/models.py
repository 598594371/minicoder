from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, List


@dataclass
class Bookmark:
    id: int
    title: str
    url: str
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Bookmark":
        return cls(
            id=int(data["id"]),
            title=str(data["title"]),
            url=str(data["url"]),
            tags=[str(tag) for tag in data.get("tags", [])],
        )
