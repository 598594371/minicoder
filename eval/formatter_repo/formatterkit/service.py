from __future__ import annotations

import csv
import io
import json
from typing import Any, Iterable, List, Mapping


def format_records(
    records: Iterable[Mapping[str, Any]],
    fmt: str,
) -> str:
    rows: List[Mapping[str, Any]] = [dict(item) for item in records]
    fmt = fmt.strip().lower()

    if fmt == "json":
        return json.dumps(rows, indent=2, ensure_ascii=False) + "\n"

    if fmt == "csv":
        if not rows:
            return ""
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=list(rows[0].keys()),
        )
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue()

    if fmt == "text":
        if not rows:
            return ""
        lines = []
        for row in rows:
            parts = [
                "{}={}".format(key, row[key])
                for key in row
            ]
            lines.append("; ".join(parts))
        return "\n".join(lines) + "\n"

    raise ValueError("unsupported format: {}".format(fmt))
