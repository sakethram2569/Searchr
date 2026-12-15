import random

from boolean_query import intersect, union


def make_postings(doc_ids, source):
    return [
        {"doc_id": doc_id, "source": source}
        for doc_id in doc_ids
    ]


def reference_intersection(a, b):
    """Set-membership reference, independent of two-pointer traversal."""
    b_ids = {posting["doc_id"] for posting in b}

    return [
        posting for posting in a
        if posting["doc_id"] in b_ids
    ]


def reference_union(a, b):
    """Dictionary-based reference; left posting wins on duplicate IDs."""
    by_id = {
        posting["doc_id"]: posting
        for posting in b
    }

    by_id.update({
        posting["doc_id"]: posting
        for posting in a
    })

    return [
        by_id[doc_id]
        for doc_id in sorted(by_id)
    ]


def test_intersect_matches_reference_on_random_inputs():
    rng = random.Random(20261215)

    for trial in range(500):
        a_ids = sorted(
            rng.sample(range(100), rng.randint(0, 30))
        )
        b_ids = sorted(
            rng.sample(range(100), rng.randint(0, 30))
        )

        a = make_postings(a_ids, "left")
        b = make_postings(b_ids, "right")

        actual = intersect(a, b)
        expected = reference_intersection(a, b)

        assert actual == expected, (
            f"Intersection mismatch in trial {trial}: "
            f"a={a_ids}, b={b_ids}"
        )


def test_union_matches_reference_on_random_inputs():
    rng = random.Random(20261216)

    for trial in range(500):
        a_ids = sorted(
            rng.sample(range(100), rng.randint(0, 30))
        )
        b_ids = sorted(
            rng.sample(range(100), rng.randint(0, 30))
        )

        a = make_postings(a_ids, "left")
        b = make_postings(b_ids, "right")

        actual = union(a, b)
        expected = reference_union(a, b)

        assert actual == expected, (
            f"Union mismatch in trial {trial}: "
            f"a={a_ids}, b={b_ids}"
        )


def test_intersect_handles_matches_after_multiple_advances():
    a = make_postings([1, 2, 3, 4, 5], "left")
    b = make_postings([0, 3, 4, 5, 8], "right")

    assert intersect(a, b) == reference_intersection(a, b)


def test_union_preserves_elements_skipped_by_pointer_advancement():
    a = make_postings([1, 3, 5, 8], "left")
    b = make_postings([2, 6, 9], "right")

    assert union(a, b) == reference_union(a, b)

from boolean_query import intersect


class CountingList(list):
    def __init__(self, values):
        super().__init__(values)
        self.access_count = 0

    def __getitem__(self, index):
        self.access_count += 1
        return super().__getitem__(index)


def test_intersection_preserves_linear_pointer_traversal():
    # The first common document occurs late in the second list.
    a = CountingList([
        {"doc_id": i}
        for i in range(100, 150)
    ])

    b = CountingList([
        {"doc_id": i}
        for i in range(150)
    ])

    result = intersect(a, b)

    assert [item["doc_id"] for item in result] == list(range(100, 150))

    # A two-pointer intersection should perform a linear number
    # of indexed reads. This deterministic budget avoids timing tests.
    total_reads = a.access_count + b.access_count

    assert total_reads <= 5 * (len(a) + len(b))