from __future__ import annotations

from pathlib import Path

from bookmarks.cli import main
from bookmarks.service import BookmarkBook


def test_add_list_delete(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    first = book.add("Docs", "https://example.com/docs")
    second = book.add("Home", "https://example.com")
    assert [item.id for item in book.list_bookmarks()] == [
        first.id,
        second.id,
    ]
    book.delete(first.id)
    assert [item.title for item in book.list_bookmarks()] == [
        "Home"
    ]


def test_rejects_empty_fields(tmp_path: Path):
    book = BookmarkBook.open(tmp_path / "b.json")
    try:
        book.add(" ", "https://x")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_cli_add_and_list(tmp_path: Path, capsys):
    database = tmp_path / "b.json"
    assert (
        main(
            [
                "--db",
                str(database),
                "add",
                "Docs",
                "https://example.com",
            ]
        )
        == 0
    )
    assert main(["--db", str(database), "list"]) == 0
    output = capsys.readouterr().out
    assert "#1 Docs https://example.com" in output


def test_persist_across_reopen(tmp_path: Path):
    path = tmp_path / "b.json"
    book = BookmarkBook.open(path)
    book.add("A", "https://a.test")
    reopened = BookmarkBook.open(path)
    assert reopened.list_bookmarks()[0].url == "https://a.test"
