import pytest

from boolean_query import filter_by_exact_phrases


def build_postings(term_positions_by_doc):
    postings_by_term = {}

    for doc_id, term_positions in term_positions_by_doc.items():
        for term, positions in term_positions.items():
            postings_by_term.setdefault(term, {})[doc_id] = {
                "positions": positions
            }

    return postings_by_term


@pytest.mark.parametrize(
    "candidate_ids, phrases, documents, expected",
    [
        # Exact match exists: filter out non-matching documents.
        (
            {1, 2},
            [["oil", "price"]],
            {
                1: {"oil": [0], "price": [1]},
                2: {"oil": [0], "price": [5]},
            },
            {1},
        ),

        # No exact match: preserve original candidates.
        (
            {1, 2, 3},
            [["tax", "oil", "price"]],
            {
                1: {"tax": [5], "oil": [0], "price": [1]},
                2: {"tax": [9], "oil": [2], "price": [3]},
                3: {"tax": [0], "oil": [5], "price": [6]},
            },
            {1, 2, 3},
        ),

        # Multiple phrases: every phrase must match.
        (
            {1, 2},
            [["oil", "price"], ["tax", "report"]],
            {
                1: {
                    "oil": [0], "price": [1],
                    "tax": [5], "report": [6],
                },
                2: {
                    "oil": [0], "price": [1],
                    "tax": [5], "report": [9],
                },
            },
            {1},
        ),

        # Neither document satisfies all phrases: fallback.
        (
            {1, 2},
            [["oil", "price"], ["tax", "report"]],
            {
                1: {
                    "oil": [0], "price": [1],
                    "tax": [5], "report": [9],
                },
                2: {
                    "oil": [0], "price": [4],
                    "tax": [5], "report": [6],
                },
            },
            {1, 2},
        ),

        # No phrases: return all candidates.
        (
            {1, 2, 3},
            [],
            {1: {}, 2: {}, 3: {}},
            {1, 2, 3},
        ),
    ],
)
def test_filter_by_exact_phrases(
    candidate_ids, phrases, documents, expected
):
    postings = build_postings(documents)

    actual = filter_by_exact_phrases(
        candidate_ids,
        phrases,
        postings
    )

    assert actual == expected