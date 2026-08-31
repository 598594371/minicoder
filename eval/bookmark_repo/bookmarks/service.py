from __future__ import annotations

from pathlib import Path

from .models import Bookmark
from .storage import JsonStorage


class BookmarkBook:
    def __init__(self, storage: JsonStorage) -> None:
        self._storage = storage
        state = storage.load()
        self._next_id = int(state["next_id"])
        self._bookmarks = [
            Bookmark.from_dict(item)
            for item in state["bookmarks"]
        ]

    @classmethod
    def open(cls, path: Path) -> "BookmarkBook":
        return cls(JsonStorage(path))

    def add(self, title: str, url: str) -> Bookmark:
        title = title.strip()
        url = url.strip()
        if not title:
            raise ValueError("title must not be empty")
        if not url:
            raise ValueError("url must not be empty")

        bookmark = Bookmark(
            id=self._next_id,
            title=title,
            url=url,
        )
        self._next_id += 1
        self._bookmarks.append(bookmark)
        self._persist()
        return bookmark

    def list_bookmarks(self) -> list[Bookmark]:
        return list(self._bookmarks)

    def delete(self, bookmark_id: int) -> Bookmark:
        bookmark = self._get(bookmark_id)
        self._bookmarks = [
            item
            for item in self._bookmarks
            if item.id != bookmark_id
        ]
        self._persist()
        return bookmark

    def _get(self, bookmark_id: int) -> Bookmark:
        for bookmark in self._bookmarks:
            if bookmark.id == bookmark_id:
                return bookmark
        raise KeyError(
            "bookmark {} not found".format(bookmark_id)
        )

    def _persist(self) -> None:
        self._storage.save(
            {
                "next_id": self._next_id,
                "bookmarks": [
                    item.to_dict() for item in self._bookmarks
                ],
            }
        )
