import pickle
from collections import Counter, defaultdict

import pytest
from fastapi.testclient import TestClient

import main as search_main
from tokenizer import tokenize_with_surface


class FakeCursor:
    """Minimal database cursor implementing the queries used by main.py."""

    def __init__(self, documents):
        self.documents = documents
        self.query = ""
        self.params = None

    def execute(self, query, params=None):
        self.query = query
        self.params = params

    def fetchone(self):
        doc_id = self.params[0]
        document = self.documents.get(doc_id)

        if document is None:
            return None

        if "url" in self.query.lower():
            return (
                document["title"],
                document["content"],
                document["url"],
            )

        return (
            document["title"],
            document["content"],
        )

    def close(self):
        pass


class FakeConnection:
    def __init__(self, documents):
        self.documents = documents

    def cursor(self):
        return FakeCursor(self.documents)


class FakeConnectionPool:
    """In-memory replacement for PostgreSQL's connection pool."""

    def __init__(self, documents):
        self.documents = documents
        self.closed = False

    def getconn(self):
        return FakeConnection(self.documents)

    def putconn(self, connection):
        pass

    def closeall(self):
        self.closed = True


def build_test_index(documents):
    """Build a small index with the same data layout as indexer.py."""

    inverted_index = defaultdict(list)
    doc_lengths = {}
    term_doc_freq = defaultdict(int)
    surface_counts = defaultdict(Counter)

    for doc_id, document in documents.items():
        pairs = tokenize_with_surface(document["content"])
        tokens = [stem for _, stem in pairs]

        doc_lengths[doc_id] = len(tokens)

        positions_by_term = defaultdict(list)

        for position, (raw, stem) in enumerate(pairs):
            positions_by_term[stem].append(position)
            surface_counts[stem][raw] += 1

        for term, positions in positions_by_term.items():
            tf = len(positions) / len(tokens) if tokens else 0

            inverted_index[term].append({
                "doc_id": doc_id,
                "positions": positions,
                "tf": tf,
            })

            term_doc_freq[term] += 1

    total_docs = len(documents)
    avg_dl = sum(doc_lengths.values()) / total_docs

    return {
        "inverted_index": dict(inverted_index),
        "doc_lengths": doc_lengths,
        "term_doc_freq": dict(term_doc_freq),
        "total_docs": total_docs,
        "avg_dl": avg_dl,
        "term_display_form": {
            term: counts.most_common(1)[0][0]
            for term, counts in surface_counts.items()
        },
        "surface_vocab": {
            raw: (term, count)
            for term, counts in surface_counts.items()
            for raw, count in counts.items()
        },
    }


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    """Start the real FastAPI application with isolated test resources."""

    documents = {
        1: {
            "title": "Search Engine Basics",
            "content": "Search engines retrieve useful information.",
            "url": "https://example.test/doc/1",
        },
        2: {
            "title": "Search Engine Testing",
            "content": "Search engine testing checks reliable results.",
            "url": "https://example.test/doc/2",
        },
    }

    index_data = build_test_index(documents)

    # The production lifespan loads index.pkl from the current directory.
    with (tmp_path / "index.pkl").open("wb") as file:
        pickle.dump(index_data, file)

    monkeypatch.chdir(tmp_path)

    fake_pool = FakeConnectionPool(documents)

    # Replace only the external database connection pool.
    monkeypatch.setattr(
        search_main.pg_pool,
        "SimpleConnectionPool",
        lambda *args, **kwargs: fake_pool,
    )

    # Entering the context runs the actual FastAPI lifespan.
    with TestClient(search_main.app) as client:
        yield client


def test_search_returns_ranked_documents(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search", "size": 10},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 2
    assert payload["page"] == 1
    assert payload["size"] == 10
    assert len(payload["results"]) == 2
    assert payload["time_ms"] >= 0

    for result in payload["results"]:
        assert result["id"] in (1, 2)
        assert result["title"]
        assert result["url"].startswith("https://")
        assert isinstance(result["score"], (int, float))
        assert result["score"] > 0


def test_search_pagination_returns_distinct_documents(api_client):
    first_page = api_client.get(
        "/search",
        params={"q": "search", "page": 1, "size": 1},
    ).json()

    second_page = api_client.get(
        "/search",
        params={"q": "search", "page": 2, "size": 1},
    ).json()

    first_ids = {item["id"] for item in first_page["results"]}
    second_ids = {item["id"] for item in second_page["results"]}

    assert first_page["total"] == 2
    assert second_page["total"] == 2
    assert first_ids
    assert second_ids
    assert first_ids.isdisjoint(second_ids)


def test_search_unknown_term_returns_empty_results(api_client):
    response = api_client.get(
        "/search",
        params={"q": "qzxvunknown"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["results"] == []
    assert payload["total"] == 0


def test_autocomplete_returns_matching_suggestions(api_client):
    response = api_client.get(
        "/autocomplete",
        params={"prefix": "se", "limit": 5},
    )

    assert response.status_code == 200
    assert "search" in response.json()["suggestions"]


def test_document_returns_highlighted_content(api_client):
    response = api_client.get(
        "/document/1",
        params={"q": "search"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["title"] == "Search Engine Basics"
    assert "<mark>" in payload["content"]
    assert "</mark>" in payload["content"]


def test_missing_document_returns_404(api_client):
    response = api_client.get("/document/999")

    assert response.status_code == 404


def test_search_rejects_page_zero(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search", "page": 0},
    )

    assert response.status_code == 422


def test_search_rejects_zero_page_size(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search", "size": 0},
    )

    assert response.status_code == 422


def test_search_rejects_excessive_page_size(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search", "size": 101},
    )

    assert response.status_code == 422


def test_autocomplete_rejects_zero_limit(api_client):
    response = api_client.get(
        "/autocomplete",
        params={"prefix": "se", "limit": 0},
    )

    assert response.status_code == 422

def test_autocomplete_rejects_excessive_limit(api_client):
    response = api_client.get(
        "/autocomplete",
        params={"prefix": "se", "limit": 51},
    )

    assert response.status_code == 422

def test_search_falls_back_to_or_when_and_has_no_matches(api_client):
    response = api_client.get(
        "/search",
        params={"q": "information testing"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 2
    assert {item["id"] for item in payload["results"]} == {1, 2}


def test_search_multi_term_query_returns_ranked_results(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search engine"},
    )

    assert response.status_code == 200

    payload = response.json()
    scores = [item["score"] for item in payload["results"]]

    assert payload["total"] == 2
    assert len(scores) == 2
    assert all(score > 0 for score in scores)
    assert scores == sorted(scores, reverse=True)


def test_search_applies_excluded_terms(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search -testing"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 1
    assert payload["results"][0]["id"] == 1


def test_search_exact_phrase_filters_documents(api_client):
    response = api_client.get(
        "/search",
        params={"q": '"useful information"'},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 1
    assert payload["results"][0]["id"] == 1


def test_search_multiple_quoted_phrases(api_client):
    response = api_client.get(
        "/search",
        params={"q": '"search engines" "useful information"'},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 1
    assert payload["results"][0]["id"] == 1


def test_search_phrase_containing_only_stopwords(api_client):
    response = api_client.get(
        "/search",
        params={"q": '"the and"'},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["results"] == []
    assert payload["total"] == 0


def test_search_corrects_misspelled_term(api_client):
    response = api_client.get(
        "/search",
        params={"q": "serch"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["corrected_query"] == "search"
    assert payload["total"] == 2


def test_search_does_not_correct_known_terms(api_client):
    response = api_client.get(
        "/search",
        params={"q": "search"},
    )

    assert response.status_code == 200
    assert response.json()["corrected_query"] is None


def test_search_handles_uncorrectable_terms(api_client):
    response = api_client.get(
        "/search",
        params={"q": "qzxvunknown"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["results"] == []
    assert payload["total"] == 0
    assert payload["corrected_query"] is None

def test_search_does_not_spell_correct_excluded_words(api_client):
    # "-tseting" is a typo; it must not be "corrected" into an exclusion
    # of some real word, which would silently remove documents.
    response = api_client.get("/search", params={"q": "search -tetsing"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["corrected_query"] is None


def test_corrected_query_shows_words_not_stems(api_client):
    response = api_client.get("/search", params={"q": "serch engines"})

    assert response.status_code == 200
    # the user's real word "engines" is kept, never the stem "engin"
    assert response.json()["corrected_query"] == "search engines"
