from __future__ import annotations

from formatterkit.service import format_records


def test_json_format():
    text = format_records(
        [{"name": "a", "n": 1}],
        "json",
    )
    assert '"name": "a"' in text
    assert text.endswith("\n")


def test_csv_format():
    text = format_records(
        [{"name": "a", "n": 1}, {"name": "b", "n": 2}],
        "csv",
    )
    lines = text.strip().splitlines()
    assert lines[0] == "name,n"
    assert "a,1" in lines[1]


def test_text_format():
    text = format_records(
        [{"name": "a", "n": 1}],
        "text",
    )
    assert text == "name=a; n=1\n"


def test_empty_and_invalid():
    assert format_records([], "csv") == ""
    assert format_records([], "text") == ""
    try:
        format_records([], "xml")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
