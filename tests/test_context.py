from minicoder.context import truncate_text


def test_truncate_text_keeps_both_ends() -> None:
    text = "A" * 100 + "B" * 100

    truncated = truncate_text(
        text,
        80,
    )

    assert len(truncated) <= 80

    assert truncated.startswith("A")

    assert truncated.endswith("B")

    assert "<truncated>" in truncated


def test_short_text_is_unchanged() -> None:
    assert truncate_text(
        "hello",
        100,
    ) == "hello"