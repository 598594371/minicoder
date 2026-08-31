from __future__ import annotations

from pathlib import Path

from .models import User
from .storage import JsonStorage


class UserDirectory:
    """In-memory user directory backed by JsonStorage."""

    def __init__(self, storage: JsonStorage) -> None:
        self._storage = storage
        state = storage.load()
        self._next_id = int(state["next_id"])
        self._users = [
            User.from_dict(item) for item in state["users"]
        ]

    @classmethod
    def open(cls, path: Path) -> "UserDirectory":
        return cls(JsonStorage(path))

    def create_user(
        self,
        username: str,
        email: str,
        age: int,
    ) -> User:
        username = username.strip()
        email = email.strip()

        # Duplicated inline validation (intentional for refactor task).
        if len(username) < 3 or len(username) > 20:
            raise ValueError("username length must be 3-20")
        if not all(
            ch.isalnum() or ch == "_" for ch in username
        ):
            raise ValueError(
                "username must be alphanumeric or underscore"
            )
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("email is invalid")
        if age < 13 or age > 120:
            raise ValueError("age must be between 13 and 120")

        for existing in self._users:
            if existing.username.lower() == username.lower():
                raise ValueError("username already exists")

        user = User(
            id=self._next_id,
            username=username,
            email=email,
            age=age,
        )
        self._next_id += 1
        self._users.append(user)
        self._persist()
        return user

    def update_email(self, user_id: int, email: str) -> User:
        email = email.strip()

        # Same email checks duplicated here on purpose.
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("email is invalid")

        user = self._get(user_id)
        user.email = email
        self._persist()
        return user

    def update_age(self, user_id: int, age: int) -> User:
        # Same age checks duplicated here on purpose.
        if age < 13 or age > 120:
            raise ValueError("age must be between 13 and 120")

        user = self._get(user_id)
        user.age = age
        self._persist()
        return user

    def get(self, user_id: int) -> User:
        return self._get(user_id)

    def list_users(self) -> list[User]:
        return list(self._users)

    def _get(self, user_id: int) -> User:
        for user in self._users:
            if user.id == user_id:
                return user
        raise KeyError("user {} not found".format(user_id))

    def _persist(self) -> None:
        self._storage.save(
            {
                "next_id": self._next_id,
                "users": [
                    user.to_dict() for user in self._users
                ],
            }
        )
