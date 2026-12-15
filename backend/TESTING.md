\# Searchr — Software Testing and Performance Engineering



\## 1. Overview



This document describes the testing and performance engineering work performed on the Searchr backend, a FastAPI-based full-text search engine.



The objective was to improve software reliability, verify algorithmic correctness, identify defects, measure performance and establish automated testing through GitHub Actions.



\## 2. Testing Environment



| Component | Configuration |

|---|---|

| Language | Python 3.13 |

| Backend framework | FastAPI |

| Test framework | pytest |

| API testing | FastAPI TestClient |

| Coverage | pytest-cov |

| Mutation testing | mutmut |

| Operating system (local) | Windows 11 |

| CI environment | GitHub Actions, Ubuntu |

| Randomized tests | Fixed seeds for reproducibility |



\## 3. Test Architecture



The test suite is organized into unit and integration tests.



\### Unit tests



Unit tests independently verify the behavior of individual components:



\- BM25 ranking and scoring.

\- Boolean posting-list operations.

\- Inverted-index construction.

\- Document ingestion.

\- Query parsing.

\- Phrase matching and phrase ranking.

\- Text snippets and highlighting.

\- Spell correction.

\- Tokenization.

\- Trie-based autocomplete.



\### Integration tests



FastAPI integration tests use TestClient to exercise actual API routes.



Database interactions are isolated using fake connections and cursors. Tests construct temporary indexes rather than depending on a production database or a pre-existing index file.



The API tests cover search, pagination, validation, autocomplete, document retrieval, phrase queries, exclusions and spell correction.



\## 4. Correctness and Edge-Case Testing



The suite includes tests for:



\- Empty inputs and empty corpora.

\- Unknown query terms.

\- Missing posting-list entries.

\- Multiple query terms.

\- Invalid pagination parameters.

\- Missing documents.

\- Prefixes that are not complete Trie entries.

\- Zero and negative autocomplete limits.

\- Phrase queries with missing terms.



\### Independent reference testing



Boolean posting-list operations are compared against independent set-based reference implementations using deterministic randomized inputs.



Phrase matching is also checked against an independent brute-force token-stream implementation.



These tests help detect algorithmic errors that ordinary hand-written examples might miss.



\## 5. Defects Identified and Fixed



\### Trie autocomplete ranking



An early traversal cutoff could exclude high-frequency completions before the candidate set was ranked.



The implementation was changed to traverse the matching subtree and retain the best K candidates using a bounded min-heap.



\### Empty-corpus index construction



An empty corpus could cause division by zero when computing average document length.



The indexer now handles zero documents explicitly.



\### Empty-corpus ingestion



An empty database corpus could produce a NULL average token count, causing numeric formatting to fail.



The ingestion code now handles the missing average safely.



\### API validation and error handling



The API now validates pagination and autocomplete limits and returns HTTP 404 for missing documents.



Regression tests verify these behaviors.



\## 6. Test Coverage



Latest verified local result:



| Metric | Result |

|---|---:|

| Tests passed | 97 |

| Total statements measured | 472 |

| Missed statements | 8 |

| Statement coverage | 98% |



Six modules achieved 100% statement coverage:



\- bm25.py

\- boolean\_query.py

\- main.py

\- query\_parser.py

\- tokenizer.py

\- trie.py



Coverage is measured across ten backend modules.



\## 7. Mutation Testing



Mutation testing was performed using mutmut on:



\- bm25.py

\- boolean\_query.py

\- trie.py



The recorded mutation run produced:



| Mutation outcome | Count |

|---|---:|

| Killed | 202 |

| Survived | 7 |

| Timed out | 5 |

| Total | 214 |



Killed mutants indicate that the existing tests detected behavior changes introduced by those mutations.



Surviving mutants require manual review because some may be behaviorally equivalent. The five timed-out mutants included pointer-progress changes that can prevent termination.



Mutation testing helped identify missing assertions and strengthen regression tests.



\## 8. Performance Benchmarking



Two local benchmark exercises were performed.



\### Posting-list microbenchmarks



The Boolean intersection and union operations were measured with sorted posting lists of different sizes.



The measurements used repeated runs and reported median and p95 latency.



\### API-level benchmark



The API benchmark measured exact phrase search using synthetic document corpora and an in-memory mocked database.



Configuration:



\- Five warm-up requests.

\- 101 measured requests per corpus size.

\- Query: `"search engine"`.

\- Corpus sizes: 1,000, 5,000 and 10,000 documents.



Recorded results:



| Corpus size | Index construction | Search median | Search p95 |

|---:|---:|---:|---:|

| 1,000 | 93.99 ms | 7.081 ms | 10.811 ms |

| 5,000 | 395.05 ms | 20.818 ms | 33.959 ms |

| 10,000 | 921.92 ms | 36.260 ms | 60.817 ms |



Environment: Windows 11, Python 3.13.2.



\*\*Benchmark limitations:\*\* These results use synthetic documents with repeated content and a mocked in-memory database. They measure local application behavior, not production PostgreSQL latency, network overhead or performance on a representative real-world corpus.



\## 9. Continuous Integration



A GitHub Actions workflow was added at:



`.github/workflows/backend-tests.yml`



The workflow:



1\. Checks out the repository.

2\. Sets up Python 3.13.

3\. Installs development dependencies.

4\. Downloads the NLTK stopwords and Reuters corpora.

5\. Runs pytest with coverage reporting.



A CI failure exposed a missing test-data dependency: local tests had access to the NLTK Reuters corpus, but the clean GitHub runner did not.



The workflow was corrected to download the Reuters corpus explicitly.



The latest workflow run completed successfully.



\## 10. Limitations and Future Improvements



Potential next steps include:



\- Add tests for remaining uncovered statements.

\- Run benchmarks against a real PostgreSQL instance.

\- Benchmark representative, varied document content and query distributions.

\- Add larger-scale load and concurrency tests.

\- Review surviving and timed-out mutants individually.

\- Track performance changes across future releases.



\## 11. Summary



The Searchr backend testing work introduced a structured pytest suite, API integration tests, independent randomized reference testing, mutation testing, performance benchmarks and automated CI.



The work also identified and fixed defects in autocomplete ranking, empty-corpus handling and API validation.



The resulting test suite has 97 locally verified passing tests and 98% statement coverage. The GitHub Actions workflow has also completed successfully.

