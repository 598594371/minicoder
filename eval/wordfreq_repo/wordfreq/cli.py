from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .store import FrequencyStore


DEFAULT_DB = Path(".wordfreq.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wordfreq",
        description="Word frequency CLI (skeleton).",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to the JSON frequency store.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser(
        "index",
        help="Index a text file.",
    )
    index_parser.add_argument("file", type=Path)

    count_parser = subparsers.add_parser(
        "count",
        help="Count a word.",
    )
    count_parser.add_argument("word")

    top_parser = subparsers.add_parser(
        "top",
        help="Show top words.",
    )
    top_parser.add_argument(
        "n",
        nargs="?",
        type=int,
        default=10,
    )

    subparsers.add_parser("stats", help="Show store stats.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = FrequencyStore(args.db)

    try:
        if args.command == "stats":
            print(
                "tokens={} unique={}".format(
                    store.total_tokens(),
                    store.unique_words(),
                )
            )
            return 0

        if args.command == "count":
            word = args.word.strip()
            if not word:
                raise ValueError("word must not be empty")
            print(store.count(word))
            return 0

        if args.command == "top":
            for word, frequency in store.top(args.n):
                print("{} {}".format(word, frequency))
            return 0

        if args.command == "index":
            if not args.file.is_file():
                raise FileNotFoundError(
                    "file not found: {}".format(args.file)
                )
            # Intentionally unfinished in the skeleton.
            raise NotImplementedError(
                "index is not implemented yet"
            )

    except (ValueError, FileNotFoundError, NotImplementedError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
