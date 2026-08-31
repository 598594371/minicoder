"""
Acceptance tests for formatter-registry.
"""

from __future__ import annotations

import importlib
import inspect

import pytest

from formatterkit.service import format_records


def test_behavior_json_csv_text_unchanged():
    rows = [{"name": "a", "n": 1}, {"name": "b", "n": 2}]
    assert '"name": "a"' in format_records(rows, "json")
    csv_text = format_records(rows, "CSV")
    assert "name,n" in csv_text.splitlines()[0]
    assert format_records(rows[:1], "text") == "name=a; n=1\n"


def test_empty_and_unsupported_behavior():
    assert format_records([], "csv") == ""
    assert format_records([], "text") == ""
    with pytest.raises(ValueError, match="format"):
        format_records([], "xml")


def test_registry_module_or_mapping_exists():
    registry = None
    for name in (
        "formatterkit.registry",
        "formatterkit.formatters",
        "formatterkit.service",
    ):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        for attr in (
            "FORMATTERS",
            "REGISTRY",
            "formatter_registry",
            "get_formatter",
            "register_formatter",
        ):
            if hasattr(module, attr):
                registry = getattr(module, attr)
                break
        if registry is not None:
            break

    assert registry is not None, (
        "expected a formatter registry/mapping/helper"
    )


def test_core_dispatch_is_not_hardcoded_if_elif_chain():
    service = importlib.import_module("formatterkit.service")
    source = inspect.getsource(service.format_records)
    # After refactor, format_records should not branch on each format name.
    assert source.count('fmt == "json"') == 0
    assert source.count("fmt == 'json'") == 0
    assert source.count('fmt == "csv"') == 0
    assert source.count('fmt == "text"') == 0


def test_new_formatter_can_register_without_editing_dispatch():
    # Prefer an explicit register API when present.
    for name in (
        "formatterkit.registry",
        "formatterkit.formatters",
        "formatterkit.service",
    ):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        register = getattr(module, "register_formatter", None)
        if register is None:
            continue

        def fake(_rows):
            return "FAKE\n"

        register("fake", fake)
        assert format_records([{"a": 1}], "fake") == "FAKE\n"
        return

    # Fallback: mutable mapping named FORMATTERS / REGISTRY.
    for name in (
        "formatterkit.registry",
        "formatterkit.formatters",
        "formatterkit.service",
    ):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        mapping = None
        for attr in ("FORMATTERS", "REGISTRY", "formatter_registry"):
            candidate = getattr(module, attr, None)
            if isinstance(candidate, dict):
                mapping = candidate
                break
        if mapping is None:
            continue

        mapping["fake"] = lambda rows: "FAKE\n"
        assert format_records([{"a": 1}], "fake") == "FAKE\n"
        return

    raise AssertionError(
        "could not register a new formatter via registry API"
    )
