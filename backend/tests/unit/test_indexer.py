import pickle

import pytest

import indexer


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, query):
        self.query = query

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows
        self.closed = False

    def cursor(self):
        return FakeCursor(self.rows)

    def close(self):
        self.closed = True


def test_build_index_creates_correct_inverted_index(
    tmp_path, monkeypatch
):
    rows = [
        (1, "search search engine"),
        (2, "search testing"),
    ]

    connection = FakeConnection(rows)

    monkeypatch.setattr(
        indexer.psycopg2,
        "connect",
        lambda **kwargs: connection,
    )

    monkeypatch.chdir(tmp_path)

    data = indexer.build_index()

    assert data["total_docs"] == 2
    assert data["doc_lengths"] == {1: 3, 2: 2}
    assert data["avg_dl"] == pytest.approx(2.5)

    assert data["term_doc_freq"]["search"] == 2

    search_postings = {
        item["doc_id"]: item
        for item in data["inverted_index"]["search"]
    }

    assert search_postings[1]["positions"] == [0, 1]
    assert search_postings[2]["positions"] == [0]

    assert search_postings[1]["tf"] == pytest.approx(2 / 3)
    assert search_postings[2]["tf"] == pytest.approx(1 / 2)

    assert data["term_display_form"]["search"] == "search"

    assert connection.closed
    assert (tmp_path / "index.pkl").exists()

    with (tmp_path / "index.pkl").open("rb") as file:
        saved_index = pickle.load(file)

    assert saved_index == data


def test_build_index_handles_empty_corpus(
    tmp_path, monkeypatch
):
    connection = FakeConnection([])

    monkeypatch.setattr(
        indexer.psycopg2,
        "connect",
        lambda **kwargs: connection,
    )

    monkeypatch.chdir(tmp_path)

    data = indexer.build_index()

    assert data["total_docs"] == 0
    assert data["doc_lengths"] == {}
    assert data["inverted_index"] == {}
    assert data["term_doc_freq"] == {}
    assert data["avg_dl"] == 0.0