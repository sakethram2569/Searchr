import pytest

from query_parser import parse_query


@pytest.mark.parametrize(
    "raw_query, expected",
    [
        (
            "oil price report",
            {"phrases": [], "excluded": [], "free_text": "oil price report"},
        ),
        (
            '"oil price" -crude report',
            {"phrases": ["oil price"], "excluded": ["crude"], "free_text": "report"},
        ),
        (
            '"oil price" "tax report"',
            {"phrases": ["oil price", "tax report"], "excluded": [], "free_text": ""},
        ),
        (
            "-oil -tax",
            {"phrases": [], "excluded": ["oil", "tax"], "free_text": ""},
        ),
        (
            '"oil"',
            {"phrases": ["oil"], "excluded": [], "free_text": ""},
        ),
        (
            "co-operative farming",
            {"phrases": [], "excluded": [], "free_text": "co-operative farming"},
        ),
        (
            "oil - price",
            {"phrases": [], "excluded": [], "free_text": "oil price"},
        ),
        (
            'oil "price tax',
            {"phrases": [], "excluded": [], "free_text": 'oil "price tax'},
        ),
        (
            "",
            {"phrases": [], "excluded": [], "free_text": ""},
        ),
        (
            '  "oil price"   -crude   ',
            {"phrases": ["oil price"], "excluded": ["crude"], "free_text": ""},
        ),
    ],
)
def test_parse_query(raw_query, expected):
    assert parse_query(raw_query) == expected
