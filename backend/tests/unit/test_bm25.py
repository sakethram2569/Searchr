import math
import pytest

from bm25 import precompute_idf, score_document


def test_precompute_idf_gives_rare_terms_higher_weight():
    idf = precompute_idf(
        {"rare": 1, "common": 5},
        total_docs=10
    )

    assert idf["rare"] == pytest.approx(math.log(22 / 3))
    assert idf["common"] == pytest.approx(math.log(2))
    assert idf["rare"] > idf["common"]


def test_score_document_calculates_expected_score():
    postings = {
        "search": {
            7: {"tf": 0.2}
        }
    }

    score = score_document(
        ["search"],
        7,
        10,
        10,
        postings,
        {"search": 1.0}
    )

    assert score == pytest.approx(10 / 7)


def test_longer_document_gets_length_normalization():
    postings_short = {
        "search": {7: {"tf": 0.2}}
    }

    postings_long = {
        "search": {8: {"tf": 0.1}}
    }

    short_score = score_document(
        ["search"], 7, 10, 10, postings_short, {"search": 1.0}
    )

    long_score = score_document(
        ["search"], 8, 20, 10, postings_long, {"search": 1.0}
    )

    assert short_score == pytest.approx(10 / 7)
    assert long_score == pytest.approx(40 / 37)
    assert short_score > long_score


def test_missing_document_posting_returns_zero():
    postings = {"search": {}}

    score = score_document(
        ["search"], 7, 10, 10, postings, {"search": 1.0}
    )

    assert score == 0.0


def test_unknown_query_term_returns_zero():
    postings = {
        "unknown": {7: {"tf": 0.2}}
    }

    score = score_document(
        ["unknown"], 7, 10, 10, postings, {}
    )

    assert score == 0.0

def test_unknown_term_does_not_skip_later_valid_terms():
    postings = {
        "search": {
            7: {"tf": 0.2}
        }
    }

    score = score_document(
        ["unknown", "search"],
        7,
        10,
        10,
        postings,
        {"search": 1.0}
    )

    assert score == pytest.approx(10 / 7)

def test_missing_posting_entry_for_known_term_returns_zero():
    score = score_document(
        ["search"],
        7,
        10,
        10,
        {},                 # Term has no posting-list entry
        {"search": 1.0}     # But it has an IDF entry
    )

    assert score == 0.0

def test_missing_posting_does_not_skip_later_valid_terms():
    postings = {
        "search": {
            7: {"tf": 0.2}
        }
    }

    idf = {
        "missing": 1.0,
        "search": 1.0
    }

    score_with_missing_term = score_document(
        ["missing", "search"],
        7,
        10,
        10,
        postings,
        idf
    )

    score_with_valid_term_only = score_document(
        ["search"],
        7,
        10,
        10,
        postings,
        idf
    )

    assert score_with_missing_term == pytest.approx(
        score_with_valid_term_only
    )

    assert score_with_missing_term > 0

def test_score_document_accumulates_contributions_from_all_terms():
    postings = {
        "search": {
            7: {"tf": 0.2}
        },
        "engine": {
            7: {"tf": 0.1}
        }
    }

    idf = {
        "search": 1.0,
        "engine": 2.0
    }

    search_score = score_document(
        ["search"], 7, 10, 10, postings, idf
    )

    engine_score = score_document(
        ["engine"], 7, 10, 10, postings, idf
    )

    combined_score = score_document(
        ["search", "engine"], 7, 10, 10, postings, idf
    )

    assert combined_score == pytest.approx(
        search_score + engine_score
    )

    assert combined_score > search_score
    assert combined_score > engine_score