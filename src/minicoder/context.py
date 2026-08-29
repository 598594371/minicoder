def truncate_text(text: str, max_chars: int) -> str:
    """Keep useful context from both ends of a long tool result."""

    if max_chars <= 0:
        return ""

    if len(text) <= max_chars:
        return text

    marker = "\n... <truncated> ...\n"

    if max_chars <= len(marker):
        return text[:max_chars]

    remaining = max_chars - len(marker)

    head = remaining // 3
    tail = remaining - head

    return (
        text[:head]
        + marker
        + text[-tail:]
    )