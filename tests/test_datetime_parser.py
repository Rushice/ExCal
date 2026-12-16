from datetime import datetime

import pytest

import datetime_parser
from datetime_parser import parse_datetime


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 3, 15)

    monkeypatch.setattr(datetime_parser, "datetime", FixedDatetime)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("7", datetime(2024, 3, 7)),
        ("12-25", datetime(2024, 12, 25)),
        ("2023/6/5", datetime(2023, 6, 5)),
        ("2023.6.5", datetime(2023, 6, 5)),
    ],
)
def test_accepted_formats(text, expected):
    assert parse_datetime(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "16/12/26", "24-1-2", "4-1-2", "202-12-16", "20266-12-16", "2024-13-01", "2024-02-30", "soon", "1-2-3-4",
     "99999999999999999999-1-1", "99999999999999999999"],
)
def test_rejected_dates(text):
    with pytest.raises(ValueError, match="Invalid date|empty"):
        parse_datetime(text)
