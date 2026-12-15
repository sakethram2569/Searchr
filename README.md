# Searchr

![Searchr Backend CI](https://github.com/sakethram2569/Searchr/actions/workflows/backend-tests.yml/badge.svg?branch=testing-engineering)

A full-text search engine built from scratch — no Elasticsearch, no Lucene, no Solr. Searchr implements its own inverted index, BM25 ranking, Boolean query processing, phrase matching, trie-based autocomplete and BFS-based spell correction.

The project uses NLTK's **Reuters corpus** (10,788 financial news documents), stores the documents in PostgreSQL and builds a serialized in-memory search index.

## Why Searchr?

A search engine is more than a search box. A query passes through tokenization, indexing, candidate retrieval, ranking and result presentation.

Searchr implements this pipeline directly to explore how these components work, how they interact and what trade-offs their design introduces.

The project also includes a dedicated software-testing and performance-engineering layer: automated unit and API tests, independent reference implementations, randomized testing, mutation testing, benchmarks and continuous integration.

## Features

### Search and information retrieval

- **Inverted index with positional information** — maps terms to document postings containing document IDs, term frequency and token positions.
- **BM25 ranking** — uses \(k_1=1.5\) and \(b=0.75\), with term-frequency saturation and document-length normalization.
- **Boolean AND / OR / NOT**:
  - `intersect()` implements AND with a two-pointer traversal over sorted posting lists.
  - `union()` implements OR using a sorted two-pointer merge.
  - `subtract()` implements exclusion using a hash set.
  - `multi_and()` intersects the shortest posting lists first when processing three or more terms.
- **AND-first retrieval with OR fallback** — retrieves documents matching all query terms first; falls back to OR when the AND result is empty.
- **Exact phrase matching** — quoted phrases are checked using positional information in the inverted index.
- **Phrase-adjacency ranking boost** — rewards documents containing longer consecutive runs of query terms in their original query order.

### Query assistance and presentation

- **Trie-based autocomplete** — returns suggestions ranked by document frequency, displaying surface words instead of internal stems.
- **Spell correction** — performs breadth-first search over the trie using match, insertion, deletion and substitution operations, within edit distance two.
- **Highlighted snippets** — selects a sliding window that maximizes distinct query-term coverage.
- **Full-document highlighting** — uses the same position-based highlighting logic as search snippets.
- **React frontend** — includes debounced autocomplete, pagination, light/dark theme detection, query-syntax help and a document-detail modal.

### Reliability and performance engineering

- **Automated pytest suite** — covers individual backend components and API-level integration behavior.
- **Independent reference testing** — compares Boolean and phrase operations against separate, simpler reference implementations.
- **Deterministic randomized tests** — uses fixed seeds to make randomized correctness checks reproducible.
- **Mutation testing** — uses mutmut to assess whether tests detect intentionally introduced code changes.
- **Performance benchmarks** — measures posting-list operations and API search latency across synthetic corpus sizes.
- **Continuous integration** — GitHub Actions installs dependencies, downloads required NLTK data and runs tests with coverage reporting.

## Architecture

### Folder structure

```text
Searchr/
├── .github/
│   └── workflows/
│       └── backend-tests.yml       # GitHub Actions CI workflow
│
├── backend/
│   ├── benchmarks/
│   │   ├── benchmark_postings.py   # Posting-list microbenchmarks
│   │   └── benchmark_search_api.py # API-level search benchmarks
│   │
│   ├── manual_checks/              # Original manual verification scripts
│   │
│   ├── tests/
│   │   ├── unit/
│   │   │   ├── test_bm25.py
│   │   │   ├── test_boolean.py
│   │   │   ├── test_boolean_reference.py
│   │   │   ├── test_indexer.py
│   │   │   ├── test_ingest.py
│   │   │   ├── test_phrase_filter.py
│   │   │   ├── test_phrase_ranking.py
│   │   │   ├── test_query_parser.py
│   │   │   ├── test_snippet.py
│   │   │   ├── test_spellcheck.py
│   │   │   ├── test_tokenizer.py
│   │   │   └── test_trie.py
│   │   │
│   │   └── integration/
│   │       └── test_api.py         # FastAPI endpoint integration tests
│   │
│   ├── bm25.py                     # BM25 scoring and IDF
│   ├── boolean_query.py            # AND, OR, NOT and phrase operations
│   ├── download_data.py            # NLTK corpus and tokenizer data
│   ├── indexer.py                  # Inverted-index construction
│   ├── ingest.py                   # Reuters document ingestion
│   ├── main.py                     # FastAPI application and endpoints
│   ├── query_parser.py             # Query syntax parsing
│   ├── snippet.py                  # Snippet generation and highlighting
│   ├── spellcheck.py               # Trie-based BFS spell correction
│   ├── tokenizer.py                # Tokenization and stemming
│   ├── trie.py                     # Prefix trie and autocomplete
│   ├── pytest.ini                  # Pytest configuration
│   ├── pyproject.toml              # Mutation-testing configuration
│   ├── requirements.txt            # Runtime dependencies
│   └── requirements-dev.txt        # Test and development dependencies
│
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── App.css
│       ├── api.js
│       └── main.jsx
│
├── .gitignore
└── README.md
```

The generated `index.pkl`, environment files and local caches are not committed to the repository.

## Query syntax

The search box supports free-text terms, exact phrases and exclusions.

| Syntax | Meaning | Example |
|---|---|---|
| `word1 word2` | AND matching first, with OR fallback | `oil price` |
| `"word1 word2"` | Exact phrase | `"trade deficit"` |
| `-word` | Excludes documents containing a term | `-japan` |

These can be combined:

```text
"interest rate" -japan hike
```

This query requires the exact phrase `"interest rate"`, excludes documents containing `japan` and uses `hike` as an additional ranking signal.

A quoted phrase that has no exact positional match falls back to the unfiltered candidate set rather than automatically producing zero results. Exclusions remain unconditional filters.

## API reference

### `GET /search`

| Parameter | Type | Default | Validation |
|---|---|---:|---|
| `q` | string | Required | Search query |
| `page` | integer | 1 | Must be at least 1 |
| `size` | integer | 10 | 1–100 |

Returns ranked results, highlighted snippets, total result count, pagination information, query execution time and an optional corrected query.

### `GET /autocomplete`

| Parameter | Type | Default | Validation |
|---|---|---:|---|
| `prefix` | string | Required | Prefix to complete |
| `limit` | integer | 8 | 1–50 |

Returns autocomplete suggestions ranked by document frequency.

### `GET /document/{doc_id}`

| Parameter | Type | Default | Description |
|---|---|---|---|
| `doc_id` | path integer | Required | Document identifier |
| `q` | query string | Empty | Optional query for highlighting |

Returns the document title and content. Returns HTTP 404 when the requested document does not exist.

## Software testing

The backend uses **pytest** for automated unit and integration testing.

### Test organization

**Unit tests** verify individual modules, including BM25 scoring, Boolean operations, index construction, ingestion, query parsing, phrase matching, snippets, spell correction, tokenization and Trie autocomplete.

**Integration tests** use FastAPI's `TestClient` to exercise actual API routes. Database operations are isolated using fake connections and cursors, while temporary indexes make the tests independent of a locally built production index.

### Correctness testing

The test suite includes:

- Empty-input and boundary-condition tests.
- Missing posting-list and unknown-term cases.
- Query parsing and exact phrase edge cases.
- API validation, pagination and missing-document behavior.
- Randomized comparisons against independent reference implementations.

The Boolean reference tests compare posting-list operations against set-based results. Phrase-ranking tests compare the optimized implementation against a brute-force reference over token sequences. Randomized tests use fixed seeds for reproducibility.

### Coverage

Latest verified local result:

| Metric | Result |
|---|---:|
| Tests passed | 97 |
| Statements measured | 472 |
| Statements missed | 8 |
| Statement coverage | **98%** |

Six modules achieved 100% statement coverage:

`bm25.py`, `boolean_query.py`, `main.py`, `query_parser.py`, `tokenizer.py` and `trie.py`.

Coverage is measured with `pytest-cov`. The reported result is from the local Windows 11, Python 3.13.2 environment.

### Mutation testing

Mutation testing was performed with **mutmut** on `bm25.py`, `boolean_query.py` and `trie.py`.

Recorded results:

| Outcome | Mutants |
|---|---:|
| Killed | 202 |
| Survived | 7 |
| Timed out | 5 |
| Total | 214 |

Killed mutants indicate that tests detected the behavior changes introduced by those mutations. Surviving mutants require manual review because some may be behaviorally equivalent. Several timed-out mutations affected pointer progression and could prevent loops from terminating.

### Run the tests locally

From the repository root:

```powershell
cd backend

pip install -r requirements-dev.txt

python -m nltk.downloader stopwords reuters

python -m pytest -q
```

To run tests with coverage:

```powershell
python -m pytest -q `
  --cov=bm25 `
  --cov=boolean_query `
  --cov=indexer `
  --cov=ingest `
  --cov=main `
  --cov=query_parser `
  --cov=snippet `
  --cov=spellcheck `
  --cov=tokenizer `
  --cov=trie `
  --cov-report=term-missing `
  --cov-report=xml
```

To run mutation testing:

```powershell
mutmut run
```

The mutation configuration limits the selected source files and test selection.

## Performance benchmarks

Two benchmark programs are provided.

### 1. Posting-list microbenchmarks

Run:

```powershell
python -m benchmarks.benchmark_postings
```

Measures Boolean intersection and union on sorted posting lists of different sizes, reporting median and p95 latency.

### 2. API-level search benchmark

Run:

```powershell
python -m benchmarks.benchmark_search_api
```

The benchmark builds synthetic indexes and measures exact phrase search through the FastAPI application using an in-memory mocked database.

Configuration:

- Five warm-up requests per corpus size.
- 101 measured requests per corpus size.
- Exact phrase query: `"search engine"`.
- Corpus sizes: 1,000, 5,000 and 10,000 documents.

Recorded local results:

| Documents | Index construction | Search median | Search p95 |
|---:|---:|---:|---:|
| 1,000 | 93.99 ms | 7.081 ms | 10.811 ms |
| 5,000 | 395.05 ms | 20.818 ms | 33.959 ms |
| 10,000 | 921.92 ms | 36.260 ms | 60.817 ms |

Environment: Windows 11, Python 3.13.2.

**Benchmark scope:** These measurements use synthetic documents with repeated content and a mocked in-memory database. They measure local application-level behavior, not real PostgreSQL latency, network overhead or production performance on a representative corpus.

## Continuous integration

GitHub Actions runs the backend test suite through:

`.github/workflows/backend-tests.yml`

The workflow:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs development dependencies.
4. Downloads the NLTK `stopwords` and `reuters` datasets.
5. Runs pytest with coverage reporting.

The workflow runs on pushes to `main` and `testing-engineering`, and on pull requests targeting `main`.

The successful CI run verifies that the test suite can execute in a clean Ubuntu environment, rather than depending only on locally installed packages or NLTK datasets.

## Known limitation

Phrase and adjacency positions currently refer to the stopword-filtered token stream rather than preserving original token-position gaps. Consequently, removing a stopword can make two words appear adjacent for phrase matching even when they were not adjacent in the original text.

This is a known limitation of the current positional representation.

## Setup

### Prerequisites

- Python 3.11 or later.
- Node.js and npm.
- PostgreSQL running locally.

### 1. Clone the repository

```powershell
git clone https://github.com/sakethram2569/Searchr.git
cd Searchr
```

### 2. Set up the Python environment

```powershell
python -m venv venv
venv\Scripts\activate

cd backend

pip install -r requirements.txt
```

### 3. Create the PostgreSQL database and user

Run the following SQL in `psql` or your preferred PostgreSQL client:

```sql
CREATE DATABASE searchr;

CREATE USER searchr_user WITH PASSWORD 'your_password_here';

GRANT ALL PRIVILEGES ON DATABASE searchr TO searchr_user;
```

### 4. Configure environment variables

Create `backend/.env`:

```text
DB_HOST=localhost
DB_NAME=searchr
DB_USER=searchr_user
DB_PASSWORD=your_password_here
```

### 5. Download the corpus and build the index

Run these commands from the `backend` directory, in order:

```powershell
python download_data.py
python ingest.py
python indexer.py
```

This downloads the Reuters corpus and required NLTK data, loads documents into PostgreSQL and creates the serialized `index.pkl` inverted index.

### 6. Start the backend

```powershell
uvicorn main:app --reload --port 8000
```

### 7. Start the frontend

Open a separate terminal:

```powershell
cd frontend
npm install
npm run dev
```

The frontend expects the API at `http://127.0.0.1:8000`.

## Future improvements

Potential areas for further engineering work:

- Benchmark against a real PostgreSQL database and representative corpus.
- Add load and concurrency testing.
- Expand coverage of currently uncovered branches.
- Review surviving and timed-out mutation cases.
- Improve positional handling of removed stopwords.
- Track benchmark changes across releases.

## License

No license has been specified yet. Check the repository for licensing information before reusing or redistributing the code.