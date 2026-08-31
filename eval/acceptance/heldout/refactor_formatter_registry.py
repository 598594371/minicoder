"""
Acceptance tests for formatter-registry.
"""

from __future__ import annotations

import importlib
import inspect

import pytest

from formatterkit.service import format_records


def _iter_registry_modules():
    for name in (
        "formatterkit.registry",
        "formatterkit.formatters",
        "formatterkit.service",
    ):
        try:
            yield importlib.import_module(name)
        except ImportError:
            continue


def _find_register_callable(module):
    for attr in (
        "register_formatter",
        "register",
    ):
        candidate = getattr(module, attr, None)
        if callable(candidate):
            return candidate

    # Object-style: registry.register(...)
    for attr in (
        "registry",
        "formatter_registry",
        "FORMATTER_REGISTRY",
    ):
        obj = getattr(module, attr, None)
        method = getattr(obj, "register", None) if obj is not None else None
        if callable(method):
            return method
    return None


def _find_registry_mapping(module):
    for attr in (
        "FORMATTERS",
        "REGISTRY",
        "formatter_registry",
        "_REGISTRY",
        "_FORMATTERS",
    ):
        candidate = getattr(module, attr, None)
        if isinstance(candidate, dict):
            return candidate

    for attr in (
        "registry",
        "formatter_registry",
        "FORMATTER_REGISTRY",
    ):
        obj = getattr(module, attr, None)
        if obj is None:
            continue
        for map_attr in (
            "_formatters",
            "formatters",
            "_REGISTRY",
            "_FORMATTERS",
            "FORMATTERS",
        ):
            mapping = getattr(obj, map_attr, None)
            if isinstance(mapping, dict):
                return mapping
    return None


def _try_register(register, name, formatter):
    """Support register(name, fn) and decorator-style register(name)(fn)."""

    try:
        register(name, formatter)
        return True
    except TypeError:
        pass

    try:
        decorated = register(name)
    except TypeError:
        return False

    if callable(decorated):
        decorated(formatter)
        return True

    return False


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
    found = False
    for module in _iter_registry_modules():
        if _find_register_callable(module) is not None:
            found = True
            break
        if _find_registry_mapping(module) is not None:
            found = True
            break
        for attr in (
            "get_formatter",
            "register_formatter",
            "register",
            "registry",
            "FORMATTERS",
            "REGISTRY",
            "_REGISTRY",
        ):
            if hasattr(module, attr):
                found = True
                break
        if found:
            break

    assert found, "expected a formatter registry/mapping/helper"


def test_core_dispatch_is_not_hardcoded_if_elif_chain():
    service = importlib.import_module("formatterkit.service")
    source = inspect.getsource(service.format_records)
    assert source.count('fmt == "json"') == 0
    assert source.count("fmt == 'json'") == 0
    assert source.count('fmt == "csv"') == 0
    assert source.count('fmt == "text"') == 0


def test_new_formatter_can_register_without_editing_dispatch():
    def fake(_rows):
        return "FAKE\n"

    for module in _iter_registry_modules():
        register = _find_register_callable(module)
        if register is None:
            continue
        if not _try_register(register, "fake", fake):
            continue
        assert format_records([{"a": 1}], "fake") == "FAKE\n"
        return

    for module in _iter_registry_modules():
        mapping = _find_registry_mapping(module)
        if mapping is None:
            continue
        mapping["fake"] = fake
        assert format_records([{"a": 1}], "fake") == "FAKE\n"
        return

    raise AssertionError(
        "could not register a new formatter via registry API"
    )
