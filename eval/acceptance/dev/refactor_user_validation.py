"""
Acceptance tests for the user-validation-refactor task.

These live in the MiniCoder host project at
eval/acceptance/dev/refactor_user_validation.py, not inside
eval/user_validation_repo. That is intentional:

  hidden from the repository  ≠  hidden from the Agent during execution

We need the latter. The Agent workspace is a temporary copy of
eval/user_validation_repo. This file is copied into that workspace only
after the Agent run finishes, for offline scoring.
"""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path

import pytest

from userval.service import UserDirectory


def test_behavior_create_and_update_still_work(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")
    user = directory.create_user("frank", "frank@example.com", 33)
    assert user.username == "frank"

    directory.update_email(user.id, "frank@new.org")
    directory.update_age(user.id, 34)

    loaded = UserDirectory.open(tmp_path / "users.json")
    restored = loaded.get(user.id)
    assert restored.email == "frank@new.org"
    assert restored.age == 34


def test_behavior_invalid_inputs_still_rejected(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")

    with pytest.raises(ValueError, match="username"):
        directory.create_user("!!", "a@b.com", 20)

    with pytest.raises(ValueError, match="email"):
        directory.create_user("grace", "nope", 20)

    with pytest.raises(ValueError, match="age"):
        directory.create_user("grace", "grace@example.com", 9)

    directory.create_user("grace", "grace@example.com", 20)

    with pytest.raises(ValueError, match="email"):
        directory.update_email(1, "still-bad")

    with pytest.raises(ValueError, match="age"):
        directory.update_age(1, 121)


def test_duplicate_username_rule_preserved(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")
    directory.create_user("hank", "hank@example.com", 44)

    with pytest.raises(ValueError, match="username"):
        directory.create_user("HANK", "other@example.com", 45)


def test_shared_validation_module_exists():
    validation = importlib.import_module("userval.validation")

    assert hasattr(validation, "validate_username")
    assert hasattr(validation, "validate_email")
    assert hasattr(validation, "validate_age")

    # Valid inputs must be accepted (return value is not prescribed).
    validation.validate_username("ok_user")
    validation.validate_email("a@b.com")
    validation.validate_age(18)

    with pytest.raises(ValueError, match="username"):
        validation.validate_username("x")

    with pytest.raises(ValueError, match="email"):
        validation.validate_email("bad")

    with pytest.raises(ValueError, match="age"):
        validation.validate_age(5)


def test_service_routes_through_shared_validators():
    service = importlib.import_module("userval.service")
    source = inspect.getsource(service)

    assert "validation" in source
    # Must call into the shared module somehow (direct helpers or registry).
    assert (
        "validate_username" in source
        or "validate_email" in source
        or "validate_age" in source
        or "validate_field" in source
        or "validate_user" in source
    )


def test_validators_are_reused_not_reimplemented():
    service = importlib.import_module("userval.service")
    source = inspect.getsource(service)

    # Core bounds should not remain duplicated across service methods.
    assert source.count("age < 13") <= 1
    assert source.count('raise ValueError("email is invalid")') <= 1
    assert source.count("len(username) < 3") <= 1
