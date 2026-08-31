from __future__ import annotations

from pathlib import Path

import pytest

from userval.models import User
from userval.service import UserDirectory


def test_create_and_list(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")
    user = directory.create_user(
        "alice",
        "alice@example.com",
        20,
    )

    assert user.id == 1
    assert user.username == "alice"
    assert [item.username for item in directory.list_users()] == [
        "alice"
    ]


def test_update_email_and_age(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")
    directory.create_user("bob", "bob@example.com", 30)

    updated = directory.update_email(1, "bob@new.com")
    assert updated.email == "bob@new.com"

    updated = directory.update_age(1, 31)
    assert updated.age == 31


def test_invalid_username_is_rejected(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")

    with pytest.raises(ValueError, match="username"):
        directory.create_user("ab", "a@b.com", 20)

    with pytest.raises(ValueError, match="username"):
        directory.create_user("bad name", "a@b.com", 20)


def test_invalid_email_and_age_are_rejected(tmp_path: Path):
    directory = UserDirectory.open(tmp_path / "users.json")

    with pytest.raises(ValueError, match="email"):
        directory.create_user("carol", "not-an-email", 22)

    with pytest.raises(ValueError, match="age"):
        directory.create_user("carol", "carol@example.com", 12)

    directory.create_user("carol", "carol@example.com", 22)

    with pytest.raises(ValueError, match="email"):
        directory.update_email(1, "broken")

    with pytest.raises(ValueError, match="age"):
        directory.update_age(1, 200)


def test_duplicate_username_and_persistence(tmp_path: Path):
    path = tmp_path / "users.json"
    directory = UserDirectory.open(path)
    directory.create_user("dana", "dana@example.com", 40)

    with pytest.raises(ValueError, match="username"):
        directory.create_user("Dana", "other@example.com", 41)

    reopened = UserDirectory.open(path)
    assert reopened.get(1).email == "dana@example.com"
    assert User.from_dict(reopened.get(1).to_dict()).username == "dana"
