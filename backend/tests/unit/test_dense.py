import numpy as np
import pytest

from dense import DenseIndex

# Two topics. "takeover" and "acquisition" never appear in the same document,
# but both co-occur with "merger" and "bid", so LSA should treat them as related.
CORPUS = {
    1: "takeover merger bid shares board",
    2: "acquisition merger bid shares board",
    3: "takeover merger bid offer shareholders",
    4: "acquisition merger offer shareholders bid",
    5: "coffee quota export producers beans",
    6: "coffee export quota beans prices",
    7: "coffee producers prices quota export",
}


@pytest.fixture
def index():
    return DenseIndex(dims=2).fit(list(CORPUS.values()), list(CORPUS.keys()))


def test_finds_related_document_without_shared_word(index):
    ranked = [doc_id for doc_id, _ in index.search("takeover", k=7)]
    # Documents 2 and 4 never say "takeover" but are about the same thing,
    # so they must rank above every coffee document.
    assert max(ranked.index(2), ranked.index(4)) < min(ranked.index(d) for d in (5, 6, 7))


def test_results_sorted_and_limited(index):
    results = index.search("coffee quota", k=3)
    assert len(results) == 3
    scores = [s for _, s in results]
    assert scores == sorted(scores, reverse=True)
    assert {d for d, _ in results} <= {5, 6, 7}


def test_document_vectors_have_unit_length(index):
    norms = np.linalg.norm(index.doc_vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)


def test_unknown_words_return_nothing(index):
    assert index.search("zebra xylophone", k=5) == []


def test_save_and_load_round_trip(index, tmp_path):
    path = tmp_path / "dense.pkl"
    index.save(path)
    loaded = DenseIndex.load(path)
    assert loaded.search("acquisition", k=4) == index.search("acquisition", k=4)


def test_tiny_corpus_is_rejected():
    with pytest.raises(ValueError):
        DenseIndex().fit(["one lonely document"], [1])
