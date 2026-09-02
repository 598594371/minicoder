from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence


@dataclass(frozen=True)
class CostRow:
    """One row in a cost / resource table."""

    label: str

    duration_sec: float

    model_steps: int

    tool_calls: int

    prompt_tokens: int

    completion_tokens: int

    total_tokens: int

    resolved: Optional[bool] = None


def _as_int(
    value: Any,
    default: int = 0,
) -> int:

    if isinstance(value, bool):
        return default

    if isinstance(value, int):
        return value

    return default


def _as_float(
    value: Any,
    default: float = 0.0,
) -> float:

    if isinstance(value, bool):
        return default

    if isinstance(value, (int, float)):
        return float(value)

    return default


def usage_tokens(
    usage: Optional[Mapping[str, Any]],
) -> Dict[str, int]:
    """Normalize token counters from a usage mapping."""

    usage = usage or {}

    return {
        "prompt_tokens": _as_int(
            usage.get("prompt_tokens")
        ),
        "completion_tokens": _as_int(
            usage.get(
                "completion_tokens"
            )
        ),
        "total_tokens": _as_int(
            usage.get("total_tokens")
        ),
    }


def cost_row_from_task(
    task: Mapping[str, Any],
) -> CostRow:
    """Build a CostRow from a benchmark/eval task dict."""

    tokens = usage_tokens(
        task.get("usage")
        if isinstance(
            task.get("usage"),
            dict,
        )
        else {}
    )

    resolved = task.get("resolved")

    if not isinstance(
        resolved,
        bool,
    ):
        resolved = None

    return CostRow(
        label=str(
            task.get(
                "name",
                "unknown",
            )
        ),
        duration_sec=_as_float(
            task.get("duration_sec")
        ),
        model_steps=_as_int(
            task.get("model_steps")
        ),
        tool_calls=_as_int(
            task.get("tool_calls")
        ),
        prompt_tokens=tokens[
            "prompt_tokens"
        ],
        completion_tokens=tokens[
            "completion_tokens"
        ],
        total_tokens=tokens[
            "total_tokens"
        ],
        resolved=resolved,
    )


def cost_rows_from_summary(
    summary: Mapping[str, Any],
) -> List[CostRow]:
    """Extract per-task cost rows from a benchmark summary."""

    tasks = summary.get("tasks")

    if not isinstance(
        tasks,
        list,
    ):
        return []

    rows: List[CostRow] = []

    for task in tasks:

        if isinstance(
            task,
            dict,
        ):
            rows.append(
                cost_row_from_task(
                    task
                )
            )

    return rows


def summarize_cost_rows(
    rows: Sequence[CostRow],
    label: str = "TOTAL",
) -> CostRow:
    """Sum cost rows into one aggregate row."""

    return CostRow(
        label=label,
        duration_sec=sum(
            row.duration_sec
            for row in rows
        ),
        model_steps=sum(
            row.model_steps
            for row in rows
        ),
        tool_calls=sum(
            row.tool_calls
            for row in rows
        ),
        prompt_tokens=sum(
            row.prompt_tokens
            for row in rows
        ),
        completion_tokens=sum(
            row.completion_tokens
            for row in rows
        ),
        total_tokens=sum(
            row.total_tokens
            for row in rows
        ),
        resolved=None,
    )


def format_cost_table(
    rows: Iterable[CostRow],
    *,
    include_total: bool = True,
    title: Optional[str] = None,
) -> str:
    """
    Render a plain-text cost table.

    Token prices are provider-specific and intentionally omitted;
    the table reports measured tokens, steps, and wall time.
    """

    material = list(rows)

    if include_total and material:
        material = list(material) + [
            summarize_cost_rows(
                material
            )
        ]

    headers = (
        "task",
        "ok",
        "sec",
        "steps",
        "tools",
        "prompt",
        "compl",
        "total",
    )

    display_rows: List[
        List[str]
    ] = []

    for row in material:

        if row.resolved is True:
            ok = "Y"
        elif row.resolved is False:
            ok = "N"
        else:
            ok = "-"

        display_rows.append(
            [
                row.label,
                ok,
                "{:.1f}".format(
                    row.duration_sec
                ),
                str(row.model_steps),
                str(row.tool_calls),
                str(row.prompt_tokens),
                str(
                    row.completion_tokens
                ),
                str(row.total_tokens),
            ]
        )

    widths = [
        len(header)
        for header in headers
    ]

    for display in display_rows:

        for index, cell in enumerate(
            display
        ):
            widths[index] = max(
                widths[index],
                len(cell),
            )

    def fmt(
        cells: Sequence[str],
    ) -> str:

        parts = []

        for index, cell in enumerate(
            cells
        ):

            width = widths[index]

            if index == 0:
                parts.append(
                    cell.ljust(width)
                )
            else:
                parts.append(
                    cell.rjust(width)
                )

        return "  ".join(parts)

    lines: List[str] = []

    if title:
        lines.append(title)
        lines.append("")

    lines.append(fmt(headers))
    lines.append(
        "  ".join(
            "-" * width
            for width in widths
        )
    )

    for display in display_rows:
        lines.append(fmt(display))

    return "\n".join(lines)
