from __future__ import annotations

from pathlib import Path

from cachekit.service import TimedCache


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_set_and_get_before_expiry(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("a", "alpha", ttl=10)
    assert cache.get("a") == "alpha"


def test_get_after_expiry_returns_none(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("a", "alpha", ttl=5)
    clock.advance(6)
    assert cache.get("a") is None


def test_ttl_must_be_positive(tmp_path: Path):
    cache = TimedCache.open(tmp_path / "cache.json")
    try:
        cache.set("a", 1, ttl=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_persistence_roundtrip(tmp_path: Path):
    path = tmp_path / "cache.json"
    clock = FakeClock()
    cache = TimedCache.open(path, clock=clock)
    cache.set("k", 42, ttl=30)
    reloaded = TimedCache.open(path, clock=clock)
    assert reloaded.get("k") == 42
