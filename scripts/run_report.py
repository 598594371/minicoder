#!/usr/bin/env python
from __future__ import annotations

import sys

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(
        0,
        str(SRC),
    )


from minicoder.cli import (  # noqa: E402
    main,
)


if __name__ == "__main__":
    # Default to report subcommand when invoked as this script
    # with a version dir, else pass through to CLI.
    argv = sys.argv[1:]

    if (
        argv
        and not argv[0].startswith("-")
        and argv[0]
        not in {
            "fix",
            "report",
            "ablation",
            "suite",
        }
    ):
        argv = [
            "report",
            *argv,
        ]

    raise SystemExit(
        main(argv)
    )
