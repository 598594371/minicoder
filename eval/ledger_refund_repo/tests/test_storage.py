from __future__ import annotations

from pathlib import Path

from ledgerbook.models import Entry
from ledgerbook.storage import JsonStorage


def test_entry_roundtrip():
    entry = Entry(
        id=1,
        kind="charge",
        amount=500,
        description="widget",
    )
    restored = Entry.from_dict(entry.to_dict())
    assert restored == entry


def test_storage_starts_empty(tmp_path: Path):
    path = tmp_path / "ledger.json"
    storage = JsonStorage(path)
    assert storage.load() == {"next_id": 1, "entries": []}
