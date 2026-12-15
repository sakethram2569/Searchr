import math
import os
import platform
import statistics
import sys
import tempfile
import time

from unittest.mock import patch
from fastapi.testclient import TestClient

import indexer
import main


class FakeCursor:
    """Fake cursor supporting both index-building and API queries."""

    def __init__(self, documents):
        self.documents = documents
        self.query = ""
        self.params = None

    def execute(self, query, params=None):
        self.query = query.lower()
        self.params = params

    def fetchall(self):
        # Used by indexer.build_index().
        return [
            (doc_id, document["content"])
            for doc_id, document in sorted(self.documents.items())
        ]

    def fetchone(self):
        # Used by /search and /document/{doc_id}.
        if self.params is None:
            return None

        doc_id = self.params[0]
        document = self.documents.get(doc_id)

        if document is None:
            return None

        if "url" in self.query:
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

    def close(self):
        pass


class FakePool:
    def __init__(self, documents):
        self.documents = documents

    def getconn(self):
        return FakeConnection(self.documents)

    def putconn(self, connection):
        pass

    def closeall(self):
        pass


def generate_corpus(size):
    """Generate deterministic synthetic documents."""

    documents = {}

    for doc_id in range(1, size + 1):
        documents[doc_id] = {
            "title": f"Search Engine Document {doc_id}",
            "content": (
                "Search engine retrieves relevant information "
                "and ranks documents using text relevance."
            ),
            "url": f"https://example.test/doc/{doc_id}",
        }

    return documents


def percentile(values, percentile_value):
    ordered = sorted(values)

    index = max(
        0,
        math.ceil(percentile_value / 100 * len(ordered)) - 1,
    )

    return ordered[index]


def measure_search(client, repetitions=101):
    query = '"search engine"'

    # Warm-up requests.
    for _ in range(5):
        response = client.get(
            "/search",
            params={"q": query, "size": 10},
        )
        assert response.status_code == 200

    samples = []

    for _ in range(repetitions):
        start = time.perf_counter_ns()

        response = client.get(
            "/search",
            params={"q": query, "size": 10},
        )

        elapsed_ms = (
            time.perf_counter_ns() - start
        ) / 1_000_000

        assert response.status_code == 200

        payload = response.json()

        assert payload["total"] > 0
        assert len(payload["results"]) == 10

        samples.append(elapsed_ms)

    return {
        "median": statistics.median(samples),
        "p95": percentile(samples, 95),
        "minimum": min(samples),
        "maximum": max(samples),
    }


def benchmark_corpus(size):
    documents = generate_corpus(size)

    with tempfile.TemporaryDirectory() as temporary_directory:
        original_directory = os.getcwd()
        os.chdir(temporary_directory)

        try:
            # Build the real Searchr index using fake database data.
            start = time.perf_counter()

            with patch(
                "indexer.psycopg2.connect",
                return_value=FakeConnection(documents),
            ):
                indexer.build_index()

            indexing_ms = (
                time.perf_counter() - start
            ) * 1000

            # Start the actual FastAPI app with a fake connection pool.
            with patch(
                "main.pg_pool.SimpleConnectionPool",
                return_value=FakePool(documents),
            ):
                with TestClient(main.app) as client:
                    metrics = measure_search(client)

        finally:
            os.chdir(original_directory)

    print(f"\nCorpus size: {size:,} documents")
    print(f"Index construction: {indexing_ms:.2f} ms")
    print(f"Search median:      {metrics['median']:.3f} ms")
    print(f"Search p95:         {metrics['p95']:.3f} ms")
    print(f"Search minimum:     {metrics['minimum']:.3f} ms")
    print(f"Search maximum:     {metrics['maximum']:.3f} ms")


def main_benchmark():
    print("Searchr End-to-End API Benchmark")
    print("--------------------------------")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.platform()}")
    print("Database: mocked, in-memory")
    print("Warm-ups: 5 | Measured queries: 101")
    print('Query: "search engine"')

    for size in [1_000, 5_000, 10_000]:
        benchmark_corpus(size)


if __name__ == "__main__":
    main_benchmark()