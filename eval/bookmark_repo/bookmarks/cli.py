from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .service import BookmarkBook


DEFAULT_DB = Path(".bookmarks.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bookmarks",
        description="Tiny bookmark CLI.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add")
    add_parser.add_argument("title")
    add_parser.add_argument("url")

    subparsers.add_parser("list")

    delete_parser = subparsers.add_parser("delete")
    delete_parser.add_argument("id", type=int)

    return parser


def format_bookmark(bookmark) -> str:
    return "#{} {} {}".format(
        bookmark.id,
        bookmark.title,
        bookmark.url,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    book = BookmarkBook.open(args.db)

    try:
        if args.command == "add":
            bookmark = book.add(args.title, args.url)
            print("Added {}".format(format_bookmark(bookmark)))
            return 0

        if args.command == "list":
            items = book.list_bookmarks()
            if not items:
                print("No bookmarks.")
                return 0
            for bookmark in items:
                print(format_bookmark(bookmark))
            return 0

        if args.command == "delete":
            bookmark = book.delete(args.id)
            print("Deleted {}".format(format_bookmark(bookmark)))
            return 0

    except (ValueError, KeyError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
