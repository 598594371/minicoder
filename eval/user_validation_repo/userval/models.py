from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class User:
    id: int
    username: str
    email: str
    age: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "User":
        return cls(
            id=int(data["id"]),
            username=str(data["username"]),
            email=str(data["email"]),
            age=int(data["age"]),
        )
