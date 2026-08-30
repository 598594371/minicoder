from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .service import TaskBoard


DEFAULT_DB = Path(".taskboard.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskboard",
        description="A tiny CLI task manager.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to the JSON storage file.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add a new task.")
    add_parser.add_argument("title", help="Task title.")

    subparsers.add_parser("list", help="List all tasks.")

    done_parser = subparsers.add_parser("done", help="Mark a task done.")
    done_parser.add_argument("id", type=int, help="Task id.")

    remove_parser = subparsers.add_parser(
        "remove",
        help="Remove a task.",
    )
    remove_parser.add_argument("id", type=int, help="Task id.")

    return parser


def format_task(task) -> str:
    status = "x" if task.done else " "
    return "[{}] #{} {}".format(status, task.id, task.title)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    board = TaskBoard.open(args.db)

    try:
        if args.command == "add":
            task = board.add(args.title)
            print("Added {}".format(format_task(task)))
            return 0

        if args.command == "list":
            tasks = board.list_tasks()
            if not tasks:
                print("No tasks.")
                return 0
            for task in tasks:
                print(format_task(task))
            return 0

        if args.command == "done":
            task = board.complete(args.id)
            print("Done {}".format(format_task(task)))
            return 0

        if args.command == "remove":
            task = board.remove(args.id)
            print("Removed {}".format(format_task(task)))
            return 0

    except (ValueError, KeyError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
