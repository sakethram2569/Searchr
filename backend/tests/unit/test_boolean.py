from copy import deepcopy

from boolean_query import intersect, union, subtract, multi_and


def postings(*doc_ids):
    return [{"doc_id": doc_id} for doc_id in doc_ids]


def get_ids(result):
    return [posting["doc_id"] for posting in result]


def test_intersect_returns_only_common_documents():
    a = postings(1, 3, 5, 7)
    b = postings(2, 3, 5, 8)

    assert get_ids(intersect(a, b)) == [3, 5]


def test_intersect_handles_empty_inputs():
    assert intersect([], postings(1, 2)) == []
    assert intersect(postings(1, 2), []) == []


def test_union_returns_sorted_unique_documents():
    a = postings(1, 3, 5)
    b = postings(2, 3, 4)

    assert get_ids(union(a, b)) == [1, 2, 3, 4, 5]


def test_union_handles_empty_inputs():
    assert get_ids(union([], postings(1, 2))) == [1, 2]
    assert get_ids(union(postings(1, 2), [])) == [1, 2]


def test_subtract_removes_excluded_documents():
    a = postings(1, 2, 3, 4, 5)
    b = postings(2, 4)

    assert get_ids(subtract(a, b)) == [1, 3, 5]


def test_multi_and_intersects_multiple_posting_lists():
    a = postings(1, 2, 3, 5, 8)
    b = postings(2, 3, 4, 8)
    c = postings(0, 2, 3, 8, 9)

    assert get_ids(multi_and([a, b, c])) == [2, 3, 8]


def test_multi_and_returns_empty_when_an_operand_is_empty():
    a = postings(1, 2, 3)
    b = []

    assert multi_and([a, b]) == []


def test_boolean_operations_do_not_modify_input_lists():
    a = postings(1, 3, 5)
    b = postings(2, 3, 5)

    original_a = deepcopy(a)
    original_b = deepcopy(b)

    intersect(a, b)
    union(a, b)
    subtract(a, b)
    multi_and([a, b])

    assert a == original_a
    assert b == original_b
