from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

from .storage import JsonStorage


class TimedCache:
    """JSON-backed cache with per-entry TTL."""

    def __init__(
        self,
        storage: JsonStorage,
        clock=time.time,
    ) -> None:
        self._storage = storage
        self._clock = clock
        state = storage.load()
        self._entries: dict[str, dict[str, Any]] = {
            str(key): {
                "value": item["value"],
                "created_at": float(item["created_at"]),
                "ttl": float(item["ttl"]),
            }
            for key, item in state["entries"].items()
        }

    @classmethod
    def open(cls, path: Path, clock=time.time) -> "TimedCache":
        return cls(JsonStorage(path), clock=clock)

    def set(self, key: str, value: Any, ttl: float) -> None:
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        self._entries[key] = {
            "value": value,
            "created_at": float(self._clock()),
            "ttl": float(ttl),
        }
        self._persist()

    def get(self, key: str) -> Optional[Any]:
        item = self._entries.get(key)
        if item is None:
            return None

        # BUG: uses strict '>' so the exact expiry instant is treated as alive.
        # Also fails to drop expired entries, which resurrects them after reload
        # when combined with the off-by-one check below.
        expires_at = item["created_at"] + item["ttl"]
        if self._clock() > expires_at:
            return None

        return item["value"]

    def purge_expired(self) -> int:
        now = float(self._clock())
        expired = [
            key
            for key, item in self._entries.items()
            # BUG: same off-by-one: exact boundary kept alive.
            if now > item["created_at"] + item["ttl"]
        ]
        for key in expired:
            del self._entries[key]
        if expired:
            self._persist()
        return len(expired)

    def size(self) -> int:
        return len(self._entries)

    def _persist(self) -> None:
        self._storage.save({"entries": self._entries})
