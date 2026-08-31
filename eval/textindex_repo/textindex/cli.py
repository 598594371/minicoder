from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .store import TextIndex


DEFAULT_DB = Path(".textindex.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="textindex",
        description="Text index CLI (skeleton).",
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser("index")
    index_parser.add_argument("file", type=Path)

    search_parser = subparsers.add_parser("search")
    search_parser.add_argument("query")

    subparsers.add_parser("stats")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    index = TextIndex(args.db)

    try:
        if args.command == "stats":
            print(
                "files={} lines={}".format(
                    index.indexed_files(),
                    index.total_lines(),
                )
            )
            return 0

        if args.command == "search":
            for line in index.search(args.query):
                print(line)
            return 0

        if args.command == "index":
            if not args.file.is_file():
                raise FileNotFoundError(
                    "file not found: {}".format(args.file)
                )
            raise NotImplementedError("index is not implemented yet")

    except (ValueError, FileNotFoundError, NotImplementedError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
