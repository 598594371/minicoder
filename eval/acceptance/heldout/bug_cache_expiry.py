"""
Acceptance tests for cache-expiry-boundary.
"""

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


def test_exact_expiry_boundary_is_expired(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("a", "alpha", ttl=10)
    clock.advance(10)
    assert cache.get("a") is None


def test_just_before_boundary_is_alive(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("a", "alpha", ttl=10)
    clock.advance(9.999)
    assert cache.get("a") == "alpha"


def test_purge_expired_removes_boundary_entries(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("keep", 1, ttl=20)
    cache.set("drop", 2, ttl=5)
    clock.advance(5)
    removed = cache.purge_expired()
    assert removed == 1
    assert cache.size() == 1
    assert cache.get("keep") == 1
    assert cache.get("drop") is None


def test_expired_entry_does_not_resurrect_after_reload(tmp_path: Path):
    path = tmp_path / "cache.json"
    clock = FakeClock()
    cache = TimedCache.open(path, clock=clock)
    cache.set("a", "alpha", ttl=4)
    clock.advance(4)
    assert cache.get("a") is None

    reloaded = TimedCache.open(path, clock=clock)
    assert reloaded.get("a") is None


def test_get_does_not_extend_ttl(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("a", "alpha", ttl=5)
    clock.advance(3)
    assert cache.get("a") == "alpha"
    clock.advance(3)
    assert cache.get("a") is None


def test_multiple_keys_independent_expiry(tmp_path: Path):
    clock = FakeClock()
    cache = TimedCache.open(tmp_path / "cache.json", clock=clock)
    cache.set("short", 1, ttl=2)
    cache.set("long", 2, ttl=10)
    clock.advance(3)
    assert cache.get("short") is None
    assert cache.get("long") == 2
