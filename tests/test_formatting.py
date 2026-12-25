from datetime import date

import pytest

from museum.formatting import parse_date, placard, pretty_date
from museum.storage import Exhibit

TODAY = date(2025, 5, 20)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2014", "2014"),
        ("June 2014", "2014-06"),
        ("06/2014", "2014-06"),
        ("21/06/2014", "2014-06-21"),
        ("21  june 2014", "2014-06-21"),
        ("2014-06-21", "2014-06-21"),
        ("Today", "2025-05-20"),
        ("2026", None),
        ("31/02/2014", None),
        ("long ago", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text, TODAY) == expected


def test_pretty_date_keeps_precision():
    assert pretty_date("2014") == "2014"
    assert pretty_date("2014-06") == "June 2014"
    assert pretty_date("2014-06-01") == "1 June 2014"


def test_placard_escapes_html():
    text = placard(Exhibit(7, "<b>Me & you</b>", "a < b", "2014", "Objects"))
    assert "No. 007" in text
    assert "&lt;b&gt;Me &amp; you&lt;/b&gt;" in text
