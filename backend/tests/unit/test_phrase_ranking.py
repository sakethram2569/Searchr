import random
import pytest

from boolean_query import phrase_run_length


def brute_force_run_length(query_terms, token_stream):
    """Independent reference implementation using an ordered token stream."""

    n = len(query_terms)

    if n < 2:
        return n

    best = 1

    for i in range(n):
        for start in range(len(token_stream)):
            if token_stream[start] != query_terms[i]:
                continue

            run = 1
            pos = start

            for qi in range(i + 1, n):
                if (
                    pos + 1 < len(token_stream)
                    and token_stream[pos + 1] == query_terms[qi]
                ):
                    run += 1
                    pos += 1
                else:
                    break

            best = max(best, run)

    return best


def positions_from_stream(query_terms, token_stream):
    """Convert tokens into the positional-postings representation."""

    postings_by_term = {}

    for term in set(query_terms):
        positions = [
            i for i, token in enumerate(token_stream)
            if token == term
        ]

        postings_by_term[term] = {
            1: {"positions": positions}
        }

    return postings_by_term


def check_against_reference(query_terms, token_stream):
    postings = positions_from_stream(query_terms, token_stream)

    actual = phrase_run_length(query_terms, 1, postings)
    expected = brute_force_run_length(query_terms, token_stream)

    assert actual == expected


@pytest.mark.parametrize(
    "query_terms, token_stream, expected",
    [
        (
            ["oil", "price", "tax"],
            ["oil", "price", "tax"],
            3
        ),
        (
            ["oil", "price", "tax"],
            ["oil", "price", "report", "tax"],
            2
        ),
        (
            ["oil", "price", "tax"],
            ["tax", "report", "oil", "news", "price"],
            1
        ),
        (
            ["oil"],
            ["oil", "price"],
            1
        ),
        (
            ["oil", "price"],
            ["oil", "price"],
            2
        ),
        (
            ["oil", "price"],
            ["price", "oil", "news", "oil", "price"],
            2
        ),
        (
            ["oil", "oil"],
            ["oil", "oil", "price"],
            2
        ),
    ],
)
def test_phrase_run_length_known_cases(
    query_terms, token_stream, expected
):
    postings = positions_from_stream(query_terms, token_stream)

    actual = phrase_run_length(query_terms, 1, postings)

    assert actual == expected
    assert actual == brute_force_run_length(query_terms, token_stream)


def test_phrase_run_length_matches_reference_on_random_inputs():
    rng = random.Random(11)

    vocabulary = [
        "oil", "price", "tax", "report",
        "news", "market", "crude", "opec"
    ]

    for trial in range(500):
        query_length = rng.randint(2, 4)

        query_terms = rng.sample(vocabulary, query_length)

        stream_length = rng.randint(query_length, 15)

        token_stream = [
            rng.choice(vocabulary)
            for _ in range(stream_length)
        ]

        try:
            check_against_reference(query_terms, token_stream)
        except AssertionError as error:
            pytest.fail(
                f"Mismatch in randomized trial {trial}: "
                f"query={query_terms}, document={token_stream}"
            )

def test_phrase_run_length_handles_missing_term_from_postings_map():
    postings_by_term = {
        "search": {
            1: {"positions": [0, 5]}
        }
    }

    actual = phrase_run_length(
        ["search", "engine"],
        1,
        postings_by_term
    )

    assert actual == 1