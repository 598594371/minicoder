from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .service import UserDirectory


DEFAULT_DB = Path(".userval.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="userval",
        description="Tiny user directory CLI.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to the JSON storage file.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser(
        "create",
        help="Create a user.",
    )
    create_parser.add_argument("username")
    create_parser.add_argument("email")
    create_parser.add_argument("age", type=int)

    email_parser = subparsers.add_parser(
        "set-email",
        help="Update a user email.",
    )
    email_parser.add_argument("id", type=int)
    email_parser.add_argument("email")

    age_parser = subparsers.add_parser(
        "set-age",
        help="Update a user age.",
    )
    age_parser.add_argument("id", type=int)
    age_parser.add_argument("age", type=int)

    subparsers.add_parser("list", help="List users.")

    return parser


def format_user(user) -> str:
    return "#{} {} <{}> age={}".format(
        user.id,
        user.username,
        user.email,
        user.age,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    directory = UserDirectory.open(args.db)

    try:
        if args.command == "create":
            user = directory.create_user(
                args.username,
                args.email,
                args.age,
            )
            print("Created {}".format(format_user(user)))
            return 0

        if args.command == "set-email":
            user = directory.update_email(args.id, args.email)
            print("Updated {}".format(format_user(user)))
            return 0

        if args.command == "set-age":
            user = directory.update_age(args.id, args.age)
            print("Updated {}".format(format_user(user)))
            return 0

        if args.command == "list":
            users = directory.list_users()
            if not users:
                print("No users.")
                return 0
            for user in users:
                print(format_user(user))
            return 0

    except (ValueError, KeyError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
