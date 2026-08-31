from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass
class Entry:
    id: int
    kind: str
    amount: int
    charge_id: Optional[int] = None
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Entry":
        charge_id = data.get("charge_id")
        return cls(
            id=int(data["id"]),
            kind=str(data["kind"]),
            amount=int(data["amount"]),
            charge_id=(
                None if charge_id is None else int(charge_id)
            ),
            description=str(data.get("description", "")),
        )
