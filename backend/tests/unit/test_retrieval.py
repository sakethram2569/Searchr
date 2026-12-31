import pytest

from bm25 import precompute_idf
from indexer import build_index_from_rows
from retrieval import bm25_rank, rrf_fuse
from tokenizer import tokenize


def test_rrf_matches_hand_calculation():
    a = [(1, 9.0), (2, 5.0)]
    b = [(2, 0.9), (3, 0.8)]
    fused = rrf_fuse([a, b], k=60, top=3)
    assert [d for d, _ in fused] == [2, 1, 3]
    assert fused[0][1] == pytest.approx(1 / 62 + 1 / 61)  # rank 2 in a, rank 1 in b
    assert fused[1][1] == pytest.approx(1 / 61)
    assert fused[2][1] == pytest.approx(1 / 62)


def test_rrf_uses_ranks_not_scores():
    a = [(1, 100.0), (2, 99.0)]
    b = [(2, 0.02), (1, 0.01)]
    scaled = [(d, s * 1000) for d, s in b]
    assert rrf_fuse([a, b]) == rrf_fuse([a, scaled])


def test_rrf_top_limits_output():
    a = [(i, 1.0) for i in range(20)]
    assert len(rrf_fuse([a], top=5)) == 5


@pytest.fixture
def small_index():
    rows = [
        (1, "coffee export quotas were suspended"),
        (2, "coffee prices fell sharply"),
        (3, "export quotas for sugar"),
        (4, "oil output rose"),
    ]
    data = build_index_from_rows(rows)
    return data, precompute_idf(data["term_doc_freq"], data["total_docs"])


def test_bm25_rank_matches_any_word(small_index):
    data, idf = small_index
    ranked = [d for d, _ in bm25_rank(tokenize("coffee quotas"), data, idf, k=10)]
    assert ranked[0] == 1          # the only document with both words
    assert set(ranked) == {1, 2, 3}  # OR: one matching word is enough
    assert 4 not in ranked


def test_bm25_rank_unknown_words_and_k(small_index):
    data, idf = small_index
    assert bm25_rank(tokenize("zebra"), data, idf) == []
    assert len(bm25_rank(tokenize("coffee export quotas"), data, idf, k=2)) == 2
