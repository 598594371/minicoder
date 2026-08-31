"""
Acceptance tests for bookmark-tags.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bookmarks.cli import main
from bookmarks.models import Bookmark
from bookmarks.service import BookmarkBook


def test_add_with_multiple_tags(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    bookmark = book.add(
        "Docs",
        "https://example.com",
        tags=["python", "ref"],
    )
    assert bookmark.tags == ["python", "ref"]


def test_tags_are_persisted(tmp_path: Path):
    path = tmp_path / "b.json"
    book = BookmarkBook.open(path)
    book.add("Docs", "https://example.com", tags=["python"])
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["bookmarks"][0]["tags"] == ["python"]


def test_list_filters_by_tag(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    book.add("A", "https://a", tags=["work"])
    book.add("B", "https://b", tags=["fun"])
    book.add("C", "https://c", tags=["work", "fun"])

    found = book.list_bookmarks(tag="work")
    assert [item.title for item in found] == ["A", "C"]


def test_tag_matching_is_case_insensitive(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    book.add("A", "https://a", tags=["Python"])
    found = book.list_bookmarks(tag="python")
    assert len(found) == 1
    assert found[0].tags == ["python"]


def test_duplicate_and_empty_tags_handled(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    bookmark = book.add(
        "A",
        "https://a",
        tags=["x", "X", "x"],
    )
    assert bookmark.tags == ["x"]

    with pytest.raises(ValueError, match="tag"):
        book.add("B", "https://b", tags=["  "])


def test_old_storage_without_tags_is_compatible(tmp_path: Path):
    path = tmp_path / "b.json"
    path.write_text(
        json.dumps(
            {
                "next_id": 2,
                "bookmarks": [
                    {
                        "id": 1,
                        "title": "Legacy",
                        "url": "https://legacy",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    book = BookmarkBook.open(path)
    bookmark = book.list_bookmarks()[0]
    assert isinstance(bookmark, Bookmark)
    assert bookmark.tags == []


def test_cli_add_and_filter(tmp_path: Path, capsys):
    database = tmp_path / "b.json"
    assert (
        main(
            [
                "--db",
                str(database),
                "add",
                "Docs",
                "https://example.com",
                "--tag",
                "python",
                "--tag",
                "ref",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main(
            [
                "--db",
                str(database),
                "list",
                "--tag",
                "python",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "Docs" in output
