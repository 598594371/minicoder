from __future__ import annotations

from pathlib import Path

from .models import Entry
from .storage import JsonStorage


class Ledger:
    """In-memory charge/refund ledger backed by JsonStorage."""

    def __init__(self, storage: JsonStorage) -> None:
        self._storage = storage
        state = storage.load()
        self._next_id = int(state["next_id"])
        self._entries = [
            Entry.from_dict(item) for item in state["entries"]
        ]

    @classmethod
    def open(cls, path: Path) -> "Ledger":
        return cls(JsonStorage(path))

    def add_charge(
        self,
        amount: int,
        description: str = "",
    ) -> Entry:
        if amount <= 0:
            raise ValueError("charge amount must be positive")

        entry = Entry(
            id=self._next_id,
            kind="charge",
            amount=amount,
            charge_id=None,
            description=description.strip(),
        )
        self._next_id += 1
        self._entries.append(entry)
        self._persist()
        return entry

    def refund(
        self,
        charge_id: int,
        amount: int,
        description: str = "",
    ) -> Entry:
        if amount <= 0:
            raise ValueError("refund amount must be positive")

        charge = self._get_charge(charge_id)
        already_refunded = self._already_refunded(charge_id)
        remaining = charge.amount - already_refunded

        if amount > remaining:
            raise ValueError(
                "refund exceeds remaining amount for charge {}".format(
                    charge_id
                )
            )

        entry = Entry(
            id=self._next_id,
            kind="refund",
            amount=amount,
            charge_id=charge_id,
            description=description.strip(),
        )
        self._next_id += 1
        self._entries.append(entry)
        self._persist()
        return entry

    def balance(self) -> int:
        total = 0
        for entry in self._entries:
            if entry.kind == "charge":
                total += entry.amount
            elif entry.kind == "refund":
                total -= entry.amount
        return total

    def entries(self) -> list[Entry]:
        return list(self._entries)

    def _get_charge(self, charge_id: int) -> Entry:
        for entry in self._entries:
            if entry.kind == "charge" and entry.id == charge_id:
                return entry
        raise KeyError(
            "charge {} not found".format(charge_id)
        )

    def _already_refunded(self, charge_id: int) -> int:
        already = 0
        for entry in self._entries:
            if (
                entry.kind == "refund"
                and entry.charge_id == charge_id
            ):
                already = entry.amount
        return already

    def _persist(self) -> None:
        self._storage.save(
            {
                "next_id": self._next_id,
                "entries": [
                    entry.to_dict() for entry in self._entries
                ],
            }
        )
