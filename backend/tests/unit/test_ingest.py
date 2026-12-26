import ingest


def test_extract_title_and_content():
    raw = (
        "OIL PRICES RISE\n"
        "Crude oil prices increased during the trading session."
    )

    title, content = ingest.extract_title_and_content(raw)

    assert title == "Oil Prices Rise"
    assert content == raw


def test_extract_title_and_content_strips_outer_whitespace():
    raw = "\n  SEARCH ENGINE TESTING  \n  Reliable results matter.  \n"

    title, content = ingest.extract_title_and_content(raw)

    assert title == "Search Engine Testing"
    assert content == "SEARCH ENGINE TESTING  \n  Reliable results matter."


def test_title_decodes_html_entities_and_keeps_tickers_uppercase():
    raw = "EXXON &lt;XON> CUTS HEATING OIL BARGE PRICE\nOil traders said..."

    title, _ = ingest.extract_title_and_content(raw)

    assert title == "Exxon <XON> Cuts Heating Oil Barge Price"


def test_title_handles_apostrophes_abbreviations_and_hyphens():
    raw = "FED'S SEGER SAYS U.S. RATES STABLE -MINISTER\nBody text."

    title, _ = ingest.extract_title_and_content(raw)

    assert title == "Fed's Seger Says U.S. Rates Stable -Minister"


class FakeCursor:
    def __init__(self, summary):
        self.summary = summary
        self.executed_queries = []
        self.inserted_rows = None
        self.closed = False

    def execute(self, query):
        self.executed_queries.append(query)

    def executemany(self, query, rows):
        self.executed_queries.append(query)
        self.inserted_rows = list(rows)

    def fetchone(self):
        return self.summary

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_ingest_main_processes_reuters_documents(
    monkeypatch, capsys
):
    raw_documents = {
        "doc1": (
            "OIL PRICES RISE\n"
            "Crude oil prices increased."
        ),
        "empty": "   \n",
        "doc2": (
            "SEARCH ENGINE TESTING\n"
            "Reliable search works."
        ),
    }

    fake_cursor = FakeCursor(summary=(2, 6.5))
    fake_connection = FakeConnection(fake_cursor)

    monkeypatch.setattr(
        ingest.psycopg2,
        "connect",
        lambda **kwargs: fake_connection,
    )

    monkeypatch.setattr(
        ingest.reuters,
        "fileids",
        lambda: list(raw_documents.keys()),
    )

    monkeypatch.setattr(
        ingest.reuters,
        "raw",
        lambda file_id: raw_documents[file_id],
    )

    ingest.main()

    expected_rows = [
        (
            "Oil Prices Rise",
            raw_documents["doc1"].strip(),
            "reuters://doc1",
            7,
        ),
        (
            "Search Engine Testing",
            raw_documents["doc2"].strip(),
            "reuters://doc2",
            6,
        ),
    ]

    assert fake_cursor.inserted_rows == expected_rows

    assert any(
        "DROP TABLE IF EXISTS documents" in query
        for query in fake_cursor.executed_queries
    )

    assert any(
        "CREATE TABLE documents" in query
        for query in fake_cursor.executed_queries
    )

    assert fake_connection.committed
    assert fake_cursor.closed
    assert fake_connection.closed

    output = capsys.readouterr().out

    assert "Found 3 Reuters documents" in output
    assert "rows: 2" in output


def test_ingest_main_handles_empty_corpus(
    monkeypatch
):
    fake_cursor = FakeCursor(summary=(0, None))
    fake_connection = FakeConnection(fake_cursor)

    monkeypatch.setattr(
        ingest.psycopg2,
        "connect",
        lambda **kwargs: fake_connection,
    )

    monkeypatch.setattr(
        ingest.reuters,
        "fileids",
        lambda: [],
    )

    ingest.main()

    assert fake_cursor.inserted_rows == []
    assert fake_connection.committed
    assert fake_cursor.closed
    assert fake_connection.closed