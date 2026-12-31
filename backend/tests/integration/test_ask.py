"""End-to-end tests for /ask through the real FastAPI app and lifespan."""
import pickle

import pytest
from fastapi.testclient import TestClient

import main as search_main
from dense import DenseIndex
from test_api import FakeConnectionPool, build_test_index

DOCUMENTS = {
    1: {"title": "Coffee Quotas Suspended", "url": "reuters://1", "content":
        "COFFEE QUOTAS SUSPENDED\nThe coffee council suspended export quotas after producers disagreed."},
    2: {"title": "Coffee Quotas Suspended", "url": "reuters://2", "content":  # same story sent twice
        "COFFEE QUOTAS SUSPENDED\nThe coffee council suspended export quotas after producers disagreed."},
    3: {"title": "Coffee Prices Fall", "url": "reuters://3", "content":
        "COFFEE PRICES FALL\nCoffee prices fell as producers sold beans and export quotas lapsed."},
    4: {"title": "Opec Output", "url": "reuters://4", "content":
        "OPEC OUTPUT\nOPEC oil output stayed below the ceiling and crude prices rose."},
    5: {"title": "Crude Prices Rise", "url": "reuters://5", "content":
        "CRUDE PRICES RISE\nCrude oil prices rose after OPEC kept output steady."},
}


def make_client(tmp_path, monkeypatch, with_dense):
    with (tmp_path / "index.pkl").open("wb") as f:
        pickle.dump(build_test_index(DOCUMENTS), f)
    if with_dense:
        DenseIndex(dims=3).fit([d["content"] for d in DOCUMENTS.values()], list(DOCUMENTS)).save(
            tmp_path / "dense.pkl")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    pool = FakeConnectionPool(DOCUMENTS)
    monkeypatch.setattr(search_main.pg_pool, "SimpleConnectionPool", lambda *a, **k: pool)
    return TestClient(search_main.app)


@pytest.mark.parametrize("with_dense", [True, False])
def test_ask_answers_with_citations(tmp_path, monkeypatch, with_dense):
    with make_client(tmp_path, monkeypatch, with_dense) as client:
        r = client.get("/ask", params={"q": "why were coffee quotas suspended", "k": 3})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "extractive"
    assert "[1]" in body["answer"]
    titles = [s["title"] for s in body["sources"]]
    assert titles[0] == "Coffee Quotas Suspended"
    assert len(titles) == len(set(titles))  # the duplicate story is dropped
    for s in body["sources"]:
        assert s["bm25_rank"] is not None or s["dense_rank"] is not None
        if not with_dense:
            assert s["dense_rank"] is None


def test_ask_spell_corrects_the_question(tmp_path, monkeypatch):
    with make_client(tmp_path, monkeypatch, True) as client:
        body = client.get("/ask", params={"q": "cofee quotas"}).json()
    assert body["corrected_query"] == "coffee quotas"
    assert body["sources"][0]["title"].startswith("Coffee")


def test_ask_with_no_matching_words(tmp_path, monkeypatch):
    with make_client(tmp_path, monkeypatch, True) as client:
        body = client.get("/ask", params={"q": "zebra xylophone"}).json()
    assert body["sources"] == []
    assert body["mode"] == "extractive"


def test_ask_rejects_bad_k(tmp_path, monkeypatch):
    with make_client(tmp_path, monkeypatch, False) as client:
        assert client.get("/ask", params={"q": "coffee", "k": 11}).status_code == 422
