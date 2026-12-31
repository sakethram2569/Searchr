"""
Step 3 - Inverted index builder.
Reads all documents from Postgres, tokenizes them, and builds:
  - inverted_index: term -> list of {doc_id, positions, tf}
  - doc_lengths: doc_id -> token count
  - term_doc_freq: term -> number of docs containing it
  - total_docs, avg_dl
Serializes everything to index.pkl via pickle.
"""
import os
import pickle
import time
from collections import defaultdict, Counter          # <-- CHANGED: added Counter

import psycopg2
from dotenv import load_dotenv

from tokenizer import tokenize_with_surface            # <-- CHANGED: was `tokenize`

load_dotenv()

DB = dict(
    host=os.getenv("DB_HOST"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
)


def build_index():
    conn = psycopg2.connect(**DB)
    cur = conn.cursor()
    cur.execute("SELECT id, content FROM documents ORDER BY id;")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    print(f"Loaded {len(rows)} documents from Postgres. Tokenizing + indexing...")
    data = build_index_from_rows(rows)
    with open("index.pkl", "wb") as f:
        pickle.dump(data, f)
    size_mb = os.path.getsize("index.pkl") / (1024 * 1024)
    print(f"Saved index.pkl ({size_mb:.1f} MB)")

    # Dense (semantic) index for /ask. Built from the same rows so its doc ids
    # match the inverted index exactly.
    from dense import DenseIndex
    start = time.time()
    try:
        dense = DenseIndex().fit([content for _, content in rows], [doc_id for doc_id, _ in rows])
    except ValueError as exc:
        # Too few documents to learn anything (e.g. an empty table). /ask
        # then runs on BM25 alone, which is what happens when dense.pkl is missing.
        print(f"Skipped dense index: {exc}")
        return data
    dense.save("dense.pkl")
    print(f"Built dense index ({dense.dims} dims) in {time.time() - start:.1f}s, saved dense.pkl")
    return data


def build_index_from_rows(rows):
    """Build the inverted index from (doc_id, content) pairs. Kept separate
    from build_index() so tests and the offline evaluation can index a
    corpus without a database."""

    inverted_index = defaultdict(list)
    doc_lengths = {}
    term_doc_freq = defaultdict(int)
    term_surface_counts = defaultdict(Counter)          # <-- CHANGED: new line

    start = time.time()
    for doc_id, content in rows:
        pairs = tokenize_with_surface(content)          # <-- CHANGED: was tokenize(content)
        tokens = [stem for _, stem in pairs]             # <-- CHANGED: new line
        doc_lengths[doc_id] = len(tokens)

        term_positions = defaultdict(list)
        for pos, (raw, term) in enumerate(pairs):        # <-- CHANGED: unpack raw + term
            term_positions[term].append(pos)
            term_surface_counts[term][raw] += 1           # <-- CHANGED: new line

        for term, positions in term_positions.items():
            tf = len(positions) / len(tokens) if tokens else 0
            inverted_index[term].append({"doc_id": doc_id, "positions": positions, "tf": tf})
            term_doc_freq[term] += 1

    total_docs = len(rows)

    avg_dl = (
        sum(doc_lengths.values()) / total_docs
        if total_docs > 0
        else 0.0
    )

    elapsed = time.time() - start
    print(f"Indexed {total_docs} docs in {elapsed:.1f}s")
    print(f"Vocabulary size (unique terms): {len(inverted_index)}")
    print(f"Average document length: {avg_dl:.1f} tokens")

    term_display_form = {                                # <-- CHANGED: new block
        term: counts.most_common(1)[0][0] for term, counts in term_surface_counts.items()
    }

    # Every real word seen in the corpus -> (its stem, how often it appears).
    # The API uses this to spell-correct the user's actual words before
    # stemming ("companies" is a real word even though its stem "compani" isn't).
    surface_vocab = {
        raw: (term, count)
        for term, counts in term_surface_counts.items()
        for raw, count in counts.items()
    }

    data = {
        "inverted_index": dict(inverted_index),
        "doc_lengths": doc_lengths,
        "term_doc_freq": dict(term_doc_freq),
        "total_docs": total_docs,
        "avg_dl": avg_dl,
        "term_display_form": term_display_form,          # <-- CHANGED: new key
        "surface_vocab": surface_vocab,
    }
    return data


if __name__ == "__main__":
    data = build_index()
    # Adapted done-when check: "algorithm" doesn't occur in a financial-news
    # corpus, so we check a term that actually appears (e.g. "trade")
    postings = data["inverted_index"].get("trade", [])
    print(f"\nDone when check -> inverted_index['trade'] has {len(postings)} postings")
    if postings:
        print("Sample posting:", postings[0])