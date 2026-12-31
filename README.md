# Searchr — A Full-Text Search Engine Built from Scratch

![Searchr Backend CI](https://github.com/sakethram2569/Searchr/actions/workflows/backend-tests.yml/badge.svg?branch=main)

A full-text search engine built from scratch — no Elasticsearch, no Lucene, no Solr.

Searchr implements its own inverted index, BM25 ranking, Boolean query processing, positional phrase matching, Trie-based autocomplete and edit-distance spell correction. An **Ask** mode answers plain-English questions with cited sources, using hybrid retrieval (BM25 + LSA semantic search, fused with Reciprocal Rank Fusion), evaluated offline on the Reuters topic labels.

Built using **Python, FastAPI, PostgreSQL and React**, Searchr explores the fundamental algorithms and engineering decisions behind information retrieval systems.

The project also includes a dedicated software-testing and performance-engineering layer with automated unit tests, API integration tests, randomized reference testing, mutation testing, performance benchmarks and continuous integration.

![Searchr demo: autocomplete, spell correction, exact phrase with exclusion, document viewer and pagination](docs/demo.gif)

**Design report:** [docs/Searchr_Design_Report.pdf](docs/Searchr_Design_Report.pdf) covers the architecture, indexing pipeline, query processing, BM25 ranking, data design, API, testing and performance in detail. The demo is also available as [docs/demo.mp4](docs/demo.mp4).

### Screenshots

| Autocomplete | Spell correction |
|---|---|
| ![Autocomplete suggestions for "petro"](docs/screenshots/02-autocomplete.png) | ![Query "oyl prise" corrected to "oil price"](docs/screenshots/04-spell-correction.png) |
| **Exact phrase with exclusion** | **Document viewer** |
| ![Results for "interest rates" -japan](docs/screenshots/05-phrase-exclusion.png) | ![Full document with highlighted terms](docs/screenshots/07-document.png) |
| **Ask: answer with citations** | **Ask: citation opens the source** |
| ![Cited answer to "why were coffee export quotas suspended"](docs/screenshots/10-ask-answer.png) | ![Clicking a citation opens the source article](docs/screenshots/11-ask-citation.png) |

---

## 1. Features

### Information Retrieval

- **Inverted Index:** Maps terms to posting lists containing document IDs, term frequencies and positional information.
- **BM25 Ranking:** Implements probabilistic relevance ranking with term-frequency saturation and document-length normalization.
- **Boolean Query Processing:** Implements AND, OR and NOT operations over sorted posting lists.
- **Two-Pointer Algorithms:** Uses efficient two-pointer traversal for posting-list intersection and union.
- **Multi-Term Query Processing:** Intersects shorter posting lists first to reduce intermediate result sizes.
- **Exact Phrase Search:** Uses positional information to verify consecutive query terms.
- **AND-First Retrieval with OR Fallback:** Attempts to retrieve documents matching all query terms before broadening the search.
- **Phrase Ranking:** Uses consecutive query-term runs to provide an additional relevance signal.

### Query Assistance

- **Trie-Based Autocomplete:** Generates prefix completions ranked by document frequency.
- **Surface-Form Suggestions:** Displays original word forms instead of internally stemmed terms.
- **Spell Correction:** Corrects the user's actual words before stemming, using breadth-first search over a Trie of every real word in the corpus (insertion, deletion and substitution, up to 2 edits). The closest word wins; document frequency only breaks ties. Words after `-` are never corrected, and the suggestion shows the user's own words, never internal stems.
- **Highlighted Snippets:** Selects text windows that maximize query-term coverage.
- **Document Highlighting:** Highlights matching terms in retrieved documents.

### Ask: Hybrid Retrieval and Cited Answers

- **Dense retrieval (LSA):** TF-IDF matrix factored with truncated SVD into 256 dimensions, cosine similarity on unit vectors. Finds articles that use different words for the same idea ("takeover" vs "acquisition"). Runs fully offline, no model download.
- **Hybrid fusion:** BM25 and dense rankings combined with Reciprocal Rank Fusion (k = 60). It uses only ranks, so unbounded BM25 scores and cosine similarities need no normalisation.
- **Cited answers:** with a `GROQ_API_KEY`, an LLM answers from the numbered sources only. Citations to sources that do not exist are removed and reported. Without a key, or if the call fails, an extractive answer quotes the sources' best sentences by query-term IDF, so nothing is made up.
- **Duplicate removal:** Reuters often sent the same story twice. Repeated headlines are dropped so they do not take up source slots.
- **Measured, not assumed:** see the evaluation below. Fusion helps topical questions but hurts exact lookups, so `/search` stays BM25-only.

### Frontend

- React-based search interface, with Search and Ask modes.
- Ask mode renders citations as buttons that open the source article.
- Debounced autocomplete.
- Pagination.
- Light and dark theme support.
- Query-syntax assistance.
- Document detail view.

---

## 2. Architecture

Searchr follows a traditional information retrieval pipeline:

```text
                       User Query
                           |
                           v
                     Query Parsing
                           |
                           v
                        Tokenizer
                           |
                           v
                    Query Processing
                           |
                 +---------+---------+
                 |                   |
                 v                   v
           Posting Lists        Phrase Filter
                 |                   |
                 +---------+---------+
                           |
                           v
                      BM25 Ranking
                           |
                           v
                   Snippet Generation
                           |
                           v
                    FastAPI Response
                           |
                           v
                    React Frontend
```

### Core Components

| Module | Responsibility |
|---|---|
| `tokenizer.py` | Tokenization, normalization, stopword removal and stemming |
| `indexer.py` | Inverted-index construction |
| `bm25.py` | BM25 scoring and IDF calculation |
| `boolean_query.py` | AND, OR, NOT and phrase operations |
| `query_parser.py` | Query syntax parsing |
| `trie.py` | Prefix Trie and autocomplete |
| `spellcheck.py` | BFS-based spelling correction |
| `snippet.py` | Snippet generation and highlighting |
| `ingest.py` | Reuters document ingestion |
| `main.py` | FastAPI application and API endpoints |

### Index Structure

The inverted index stores information for each term, including:

- Document frequency.
- Posting lists.
- Term frequency per document.
- Token positions for phrase processing.

The index is serialized into `index.pkl` and loaded by the backend application.

---

## 3. Query Syntax

Searchr supports free-text queries, exact phrases and term exclusions.

| Syntax | Meaning | Example |
|---|---|---|
| `word1 word2` | AND matching first, with OR fallback | `oil price` |
| `"word1 word2"` | Exact phrase matching | `"trade deficit"` |
| `-word` | Excludes documents containing a term | `-japan` |

These operators can be combined:

```text
"interest rate" -japan hike
```

This query searches for the exact phrase, excludes documents containing `japan` and includes `hike` as an additional search term.

---

## 4. API Reference

The backend exposes the following endpoints.

### `GET /search`

Searches the index and returns ranked documents.

| Parameter | Type | Default | Constraint |
|---|---|---:|---|
| `q` | String | Required | Search query |
| `page` | Integer | 1 | Minimum 1 |
| `size` | Integer | 10 | Between 1 and 100 |

The response includes ranked results, highlighted snippets, total results, pagination information, query execution time and an optional corrected query.

### `GET /autocomplete`

Returns prefix-based autocomplete suggestions.

| Parameter | Type | Default | Constraint |
|---|---|---:|---|
| `prefix` | String | Required | Search prefix |
| `limit` | Integer | 8 | Between 1 and 50 |

### `GET /ask`

Answers a natural-language question from the corpus with numbered citations.

| Parameter | Type | Default | Constraint |
|---|---|---:|---|
| `q` | String | Required | Question |
| `k` | Integer | 5 | Number of sources, between 1 and 10 |

The response includes `mode` (`llm` or `extractive`), the `answer`, `invalid_citations` removed from an LLM answer, the spell-corrected question if any, and the `sources`, each with its rank in the BM25 list and in the dense list. Latency for one question repeated 60 times on a Windows laptop: median **22.9 ms** (p95 28.6 ms) in extractive mode, measured inside the handler with local PostgreSQL.

### `GET /document/{doc_id}`

Retrieves a document and its highlighted content.

An optional query can be supplied to highlight matching terms.

A missing document returns HTTP 404.

---

## 5. Folder Structure

The following structure describes the backend, frontend, testing and benchmarking components.

```text
Searchr/
│
├── .github/
│   └── workflows/
│       └── backend-tests.yml       # GitHub Actions CI: installs dependencies,
│                                   # downloads NLTK data, runs pytest + coverage
│
├── backend/
│   │
│   ├── benchmarks/
│   │   ├── __init__.py
│   │   ├── benchmark_postings.py   # Microbenchmarks for Boolean intersection
│   │   │                           # and union over sorted posting lists
│   │   └── benchmark_search_api.py # API-level benchmark across synthetic
│   │                               # corpus sizes using a mocked database
│   │
│   ├── manual_checks/              # Original standalone manual verification
│   │   └── manual_*.py             # Scripts retained separately from pytest
│   │
│   ├── tests/
│   │   │
│   │   ├── unit/
│   │   │   ├── test_answer.py      # Sentence splitting, extractive answers,
│   │   │   │                       # citation checks, LLM call with fake HTTP
│   │   │   ├── test_bm25.py        # BM25 IDF, scoring, normalization,
│   │   │   │                       # unknown terms and missing postings
│   │   │   ├── test_boolean.py     # Intersection, union, subtraction,
│   │   │   │                       # multi-term AND and input immutability
│   │   │   ├── test_boolean_reference.py
│   │   │   │                       # Randomized comparison against independent
│   │   │   │                       # set-based reference implementations
│   │   │   │                       # and pointer-traversal complexity checks
│   │   │   ├── test_dense.py       # LSA index: related words, unit vectors,
│   │   │   │                       # save/load
│   │   │   ├── test_indexer.py     # Index construction, term positions,
│   │   │   │                       # document frequencies, serialization
│   │   │   │                       # and empty-corpus handling
│   │   │   ├── test_ingest.py      # Reuters ingestion, mocked PostgreSQL,
│   │   │   │                       # title extraction and empty-corpus handling
│   │   │   ├── test_phrase_filter.py
│   │   │   │                       # Exact phrase filtering and fallback behavior
│   │   │   ├── test_phrase_ranking.py
│   │   │   │                       # Phrase-adjacency ranking and randomized
│   │   │   │                       # comparison against a brute-force reference
│   │   │   ├── test_query_parser.py
│   │   │   │                       # Quoted phrases, exclusions and free text
│   │   │   ├── test_retrieval.py   # RRF hand calculation, OR-style BM25
│   │   │   ├── test_snippet.py     # Sliding-window snippet generation
│   │   │   │                       # and position-based highlighting
│   │   │   ├── test_spellcheck.py  # BFS spell correction, edit operations,
│   │   │   │                       # edit-distance limits and candidate ranking
│   │   │   ├── test_tokenizer.py  # Tokenization, normalization and stemming
│   │   │   └── test_trie.py        # Prefix completion, frequency ranking,
│   │   │                           # limits and autocomplete edge cases
│   │   │
│   │   └── integration/
│   │       ├── test_api.py         # FastAPI TestClient integration tests:
│   │                               # search, pagination, autocomplete,
│   │                               # phrases, exclusions, spell correction,
│   │                               # highlighting and HTTP error responses
│   │       └── test_ask.py         # /ask end to end, with and without dense.pkl
│   │
│   ├── download_data.py            # Downloads NLTK Reuters corpus and required
│   │                               # linguistic resources
│   ├── ingest.py                   # Loads the 10,788 Reuters documents into
│   │                               # the PostgreSQL documents table
│   ├── tokenizer.py                # Lowercases, normalizes, removes stopwords
│   │                               # and applies Porter stemming
│   │                               # tokenize_with_surface() preserves original
│   │                               # word forms for display purposes
│   ├── indexer.py                  # Reads documents from PostgreSQL and builds
│   │                               # the inverted index:
│   │                               # term -> postings {doc_id, positions, tf}
│   │                               # Also calculates doc_lengths, term_doc_freq,
│   │                               # avg_dl and term_display_form
│   │
│   ├── bm25.py                     # BM25 scoring: precompute_idf() and
│   │                               # score_document(), k1=1.5, b=0.75
│   ├── boolean_query.py            # intersect() (AND), union() (OR),
│   │                               # subtract() (NOT), multi_and()
│   │                               # phrase_run_length() and phrase filtering
│   ├── query_parser.py             # Parses raw query strings into quoted
│   │                               # phrases, excluded words and free text
│   ├── trie.py                     # Prefix Trie for autocomplete, ranked by
│   │                               # document frequency and storing display forms
│   ├── spellcheck.py               # BFS over the Trie within edit distance <= 2
│   │                               # supports insertion, deletion and substitution
│   ├── snippet.py                  # Sliding-window snippet generation and
│   │                               # full-document position-based highlighting
│   ├── dense.py                    # LSA dense index: TF-IDF + truncated SVD,
│   │                               # cosine search, save/load
│   ├── retrieval.py                # bm25_rank (OR), dense_rank, rrf_fuse
│   ├── answer.py                   # Cited answers: LLM (Groq) with citation
│   │                               # check, extractive fallback
│   ├── evaluate_retrieval.py       # Offline BM25 vs dense vs hybrid evaluation
│   ├── main.py                     # FastAPI application; loads index.pkl and
│   │                               # PostgreSQL connection pool at startup
│   │                               # GET /search, /autocomplete, /document/{id}
│   │
│   ├── pytest.ini                  # Pytest configuration: test discovery,
│   │                               # test paths and Python import paths
│   ├── pyproject.toml              # mutmut mutation-testing configuration:
│   │                               # selected source files and test selection
│   ├── requirements.txt            # Runtime dependencies
│   ├── requirements-dev.txt        # Runtime + pytest, coverage and mutation
│   │                               # testing development dependencies
│   │
│   └── TESTING.md                  # Detailed testing methodology and results
│                                   # (include if this file is present)
│
├── docs/
│   ├── Searchr_Design_Report.pdf   # Design, architecture and evaluation report
│   ├── report/searchr_report.tex   # LaTeX source of the report
│   ├── screenshots/                # UI screenshots on the full Reuters corpus
│   ├── demo.gif                    # Short UI walkthrough (shown at the top of this README)
│   └── demo.mp4                    # Same walkthrough as video
│
├── frontend/
│   └── src/
│       ├── App.jsx                 # Main React application: search interface,
│       │                           # debounced autocomplete, pagination,
│       │                           # query help and document-detail modal
│       ├── App.css                 # Application styling and responsive layout
│       ├── api.js                  # API client pointing to the FastAPI backend
│       └── main.jsx                # React application entry point
│
├── .gitignore                      # Excludes virtual environments, .env files,
│                                   # generated indexes and testing artifacts
└── README.md                       # Project overview and documentation
```

### Generated Locally (Not Committed)

- `index.pkl` — serialized inverted index, generated by `indexer.py`.
- `.env` — local PostgreSQL configuration.
- `venv/` — Python virtual environment.
- `.pytest_cache/`, `.coverage`, `coverage.xml` — testing artifacts.
- `.mutmut-cache/` — mutation-testing cache.

---

## 6. Software Testing and Quality Engineering

A major part of the project was extending the backend with a structured and reproducible testing system.

The test suite uses **pytest**, FastAPI's `TestClient`, independent reference implementations, randomized testing and mutation testing.

### Test Architecture

The test suite is organized into unit and integration tests.

**Unit tests** verify individual components, including:

- BM25 scoring, IDF and document-length normalization.
- Boolean intersection, union and subtraction.
- Inverted-index construction.
- Document ingestion.
- Query parsing.
- Exact phrase matching and ranking.
- Snippet generation and highlighting.
- Spell correction.
- Tokenization and stemming.
- Trie autocomplete.

**Integration tests** exercise actual FastAPI routes through `TestClient`.

Database interactions are isolated using fake connections and cursors. Tests construct temporary indexes rather than depending on a pre-existing production index.

### Correctness and Edge-Case Testing

The test suite includes:

- Empty inputs and empty corpora.
- Unknown query terms.
- Missing posting-list entries.
- Multiple query terms.
- Invalid pagination parameters.
- Missing documents.
- Prefixes that are not complete Trie entries.
- Zero and negative autocomplete limits.
- Phrase queries with missing terms.

### Independent Reference Testing

To test algorithmic correctness beyond individual examples, independent reference implementations were introduced.

**Boolean operations:** Posting-list intersection and union are compared against set-based reference implementations using deterministic randomized inputs.

**Phrase ranking:** The optimized phrase-processing implementation is compared against an independent brute-force token-stream implementation.

Fixed random seeds make these tests reproducible.

### Test Coverage

Latest verified local result:

| Metric | Result |
|---|---:|
| Total tests passed | **133** |
| Statements measured | 705 |
| Statements not covered | 15 |
| Overall statement coverage | **98%** |

Eight modules achieved 100% statement coverage:

- `bm25.py`
- `boolean_query.py`
- `dense.py`
- `main.py`
- `query_parser.py`
- `retrieval.py`
- `tokenizer.py`
- `trie.py`

The Ask feature adds 25 tests: the LSA index (it must rank "acquisition" articles above coffee articles for the query "takeover", with no shared word), RRF against a hand calculation, OR-style BM25 ranking, sentence splitting around "U.S." and "Corp.", citation checking, the LLM request (with a fake HTTP client, no network), fallback when the LLM fails, and `/ask` end to end with and without a dense index.

Coverage is measured using `pytest-cov`.

### Mutation Testing

Mutation testing was performed using **mutmut** on:

- `bm25.py`
- `boolean_query.py`
- `trie.py`

The recorded mutation run produced:

| Mutation outcome | Count |
|---|---:|
| Killed | 202 |
| Survived | 7 |
| Timed out | 5 |
| Total | 214 |

A killed mutant indicates that the test suite detected a behavior change introduced by the mutation.

Surviving mutants were retained for manual review because some may be behaviorally equivalent. The timed-out mutants included changes to pointer progression that could prevent loops from terminating.

Mutation testing helped identify opportunities to strengthen assertions and regression tests beyond ordinary line coverage.

---

## 7. Defects Identified and Fixed

Testing also exposed real implementation defects.

### Trie Autocomplete Ranking

The original completion traversal used an early cutoff before ranking candidates. This could exclude high-frequency suggestions from consideration.

The implementation was changed to traverse the matching subtree and maintain the best K candidates using a bounded min-heap.

### Empty-Corpus Index Construction

Building an index from an empty corpus could cause division by zero while calculating average document length.

The implementation now handles an empty corpus explicitly.

### Empty-Corpus Ingestion

An empty database corpus could return a NULL average token count, causing numeric formatting to fail.

The ingestion logic now handles the missing average safely.

### API Input Validation

Search pagination and autocomplete limits now have explicit bounds. Missing document requests return HTTP 404.

Regression tests verify these behaviors.

### Spell Correction Picked Common Words Over Close Words

Correction chose the most frequent word within 2 edits, not the closest one, and it ran on stems after stemming. On the Reuters index, `oyl prise` became "one price", `cofee` became "corp", and the suggestion showed stems ("compani studi"). Misspelled excluded words were corrected too: `oil -cofee` silently removed 219 documents containing "corp".

The indexer now saves every real word with its corpus count (`surface_vocab`), and the API corrects the typed word before stemming: fewest edits first, frequency only as a tie-breaker, words seen once (usually typos inside the corpus) excluded from suggestions. Results after the fix: "oil price", "coffee", "companies studies", and `oil -cofee` returns the same 1,077 results as `oil`. Regression tests cover each case.

### Titles Displayed with Broken Entities

Reuters headlines contain HTML entities for ticker symbols (`&lt;XON>`), and `str.title()` was applied to the raw text, so titles appeared as "Exxon &Lt;Xon> Cuts Heating Oil Barge Price" and "Fed'S Seger Says...". Ingestion now decodes entities before title-casing and title-cases word by word: tickers and abbreviations stay uppercase ("Exxon <XON>", "U.S.") and apostrophes are handled ("Fed's"). Two regression tests cover these cases. Re-run `python ingest.py` and `python indexer.py` after updating.

### One Database Query per Result

`/search` ran a separate SQL query for every result on the page (10 round trips for a 10-result page) and sorted every matching document even when only one page was needed. It now fetches the whole page with a single `WHERE id = ANY(...)` query and keeps only the top `page × size` scores with a heap. A test asserts one database query per page, and another checks that ranked order survives the database returning rows in any order.

---

## 8. Performance Engineering and Benchmarking

Two local benchmark programs are included.

### 8.1 Posting-List Microbenchmarks

File: `backend/benchmarks/benchmark_postings.py`

Measures Boolean intersection and union over sorted posting lists of different sizes.

The benchmark reports median, p95 and minimum execution times across repeated runs.

Run it using:

```powershell
python -m benchmarks.benchmark_postings
```

### 8.2 API-Level Search Benchmark

File: `backend/benchmarks/benchmark_search_api.py`

Measures search latency through the FastAPI application using synthetic document corpora and an in-memory mocked database.

Benchmark configuration:

| Parameter | Value |
|---|---|
| Warm-up requests | 5 |
| Measured requests | 101 |
| Query | `"search engine"` |
| Corpus sizes | 1,000 / 5,000 / 10,000 |

Recorded local results:

| Documents | Index Construction | Search Median | Search p95 |
|---:|---:|---:|---:|
| 1,000 | 93.99 ms | 7.081 ms | 10.811 ms |
| 5,000 | 395.05 ms | 20.818 ms | 33.959 ms |
| 10,000 | 921.92 ms | 36.260 ms | 60.817 ms |

Environment: Windows 11, Python 3.13.2.

**Benchmark limitations:** The API benchmark uses synthetic documents with repeated content and an in-memory mocked database. These measurements evaluate local application-level behavior. They do not represent real PostgreSQL query latency, network overhead or production performance on a representative corpus.

### Original Reuters Corpus Measurements

The original project measurements recorded:

| Metric | Recorded value |
|---|---:|
| Reuters documents | 10,788 |
| Vocabulary terms | 21,521 |
| Serialized `index.pkl` size | Approximately 15.6 MB (including the word vocabulary used for spell correction) |
| Previously measured query latency | 6–25 ms |

The original latency figures were recorded across TestClient, live HTTP and browser testing. They are separate from the synthetic mocked-database benchmark above and depend on the exact corpus, index and testing environment.

### Real PostgreSQL Measurements

Full Reuters corpus in a local PostgreSQL 16 database, calling the search function directly (no HTTP), 60 runs per query, page size 10, on a Linux development machine:

| Query | Before single-query page fetch (median / p95) | After (median / p95) |
|---|---:|---:|
| `trade deficit japan` | 3.5 / 4.5 ms | 2.4 / 3.1 ms |
| `oil` | 2.3 / 2.6 ms | 1.4 / 1.7 ms |
| `market` | 2.8 / 3.9 ms | 1.7 / 1.9 ms |

The database ran on the same machine, so these numbers exclude network latency, which is where removing per-result round trips matters most.

---

### 8.3 Retrieval Quality: BM25 vs Dense vs Hybrid

`evaluate_retrieval.py` compares the three retrievers on two test sets built from the Reuters corpus.

- **Topic questions (20):** a natural question per Reuters topic label (for example `acq` → "company takeover bid and merger agreement"). An article is relevant if editors gave it that label.
- **Known-item search (500):** the headline is removed from a random article and used as the query. Exactly one article is correct.

| Retriever | Topic P@10 | Topic R@100 | Known-item MRR@10 | Known-item R@10 |
|---|---:|---:|---:|---:|
| BM25 | 0.965 | 0.430 | **0.576** | **0.702** |
| Dense (LSA) | 0.970 | **0.458** | 0.286 | 0.454 |
| Hybrid (RRF) | **0.985** | 0.451 | 0.400 | 0.584 |

What this shows:

- On topic questions, hybrid gives the best precision@10 (0.985 vs 0.965) and dense finds the most relevant articles in the top 100.
- On exact headline lookup, BM25 wins clearly. LSA compresses each article into 256 numbers and loses the exact word evidence that pins down one specific article. Fusing it in drops MRR from 0.576 to 0.400.
- Down-weighting the dense ranker does not fix this. With weight 0.25 MRR is still 0.475. RRF's scores are so close together near the top that even small dense evidence reorders BM25's best results.
- So **`/search` (keyword lookup) stays BM25-only and `/ask` (questions) uses hybrid retrieval.**

Caveats: 20 topic questions is a small set, and topic labels are a coarse relevance judgement. Results are in [docs/retrieval_eval.json](docs/retrieval_eval.json).

## 9. Continuous Integration

GitHub Actions is used to automatically run backend tests when code is pushed to the repository or a pull request is opened against `main`.

Workflow file:

```text
.github/workflows/backend-tests.yml
```

The workflow performs the following steps:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs development dependencies.
4. Downloads the required NLTK datasets (`stopwords` and `reuters`).
5. Runs pytest with coverage reporting.

A clean CI environment exposed a missing test-data dependency: the local environment had the Reuters corpus installed, but the GitHub runner did not.

The workflow was updated to download the required corpus explicitly.

The latest workflow run completed successfully.

---

## 10. Setup and Installation

### Prerequisites

- Python 3.11 or later.
- Node.js and npm.
- PostgreSQL.

### Step 1: Clone the Repository

```powershell
git clone https://github.com/sakethram2569/Searchr.git
cd Searchr
```

### Step 2: Create a Python Environment

```powershell
python -m venv venv
venv\Scripts\activate

cd backend

pip install -r requirements.txt
```

### Step 3: Configure PostgreSQL

Create a PostgreSQL database and configure the connection details in:

```text
backend/.env
```

Use the database environment-variable names expected by the backend configuration.

### Step 4: Download Data and Build the Index

Run these commands from the `backend` directory:

```powershell
python download_data.py
python ingest.py
python indexer.py
```

The process:

1. Downloads the Reuters corpus and required NLTK resources.
2. Loads the documents into PostgreSQL.
3. Reads the documents back and constructs the inverted index.
4. Serializes the index into `index.pkl`.
5. Builds the dense (LSA) index into `dense.pkl` for `/ask` (about 7 seconds).

Optional: set `GROQ_API_KEY` in `.env` to get LLM-written answers in Ask mode. Without it, Ask mode returns extractive answers.

To reproduce the retrieval evaluation (no database needed, about 50 seconds):

```powershell
python evaluate_retrieval.py
```

### Step 5: Start the Backend

```powershell
uvicorn main:app --reload --port 8000
```

### Step 6: Start the Frontend

Open another terminal:

```powershell
cd frontend

npm install
npm run dev
```

The frontend communicates with the backend at:

```text
http://127.0.0.1:8000
```

---

## 11. Running the Tests

From the repository root:

```powershell
cd backend

pip install -r requirements-dev.txt

python -m nltk.downloader stopwords reuters

python -m pytest -q
```

Run the suite with coverage:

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

Run mutation testing:

```powershell
mutmut run
```

Run the benchmarks:

```powershell
python -m benchmarks.benchmark_postings

python -m benchmarks.benchmark_search_api
```

---

## 12. Known Limitations and Future Improvements

### Known Limitation

Phrase and adjacency positions currently refer to the stopword-filtered token stream rather than preserving original token-position gaps.

Consequently, removing a stopword can make two words appear adjacent for phrase matching even when they were not adjacent in the original text.

This is a known limitation of the current positional representation.

A typo that occurs repeatedly inside the corpus itself is treated as a real word. For example, "goverment" appears 8 times in the Reuters articles, so a search for it returns those articles instead of suggesting "government".

### Future Improvements

Potential areas of further work:

- Replace LSA with neural sentence embeddings and re-run `evaluate_retrieval.py` to measure the difference.
- Route queries automatically: BM25 for exact lookups, hybrid for questions.
- Evaluate answer faithfulness (does every cited sentence support its claim?), not just retrieval.
- Benchmark the search pipeline over HTTP against a remote PostgreSQL database.
- Use a diverse corpus and representative query distributions for performance testing.
- Introduce concurrent-load and stress testing.
- Expand coverage of remaining uncovered statements where additional tests provide meaningful value.
- Review surviving and timed-out mutation cases.
- Improve positional handling of removed stopwords.
- Track performance regressions across future changes.

---

## 13. License

No license has been specified yet. Check the repository for licensing information before reusing or redistributing this project.

---

**Searchr — Understanding search engines by building one from the ground up.**