"""Offline evaluation of BM25, dense (LSA) and hybrid (RRF) retrieval.

Runs on the NLTK Reuters corpus directly, no database needed:
    python evaluate_retrieval.py

Two test sets:

1. Topic queries. Reuters articles carry editor-assigned topic labels
   (acq, crude, coffee...). For 20 frequent topics we wrote a natural
   question a user might type, avoiding the label word where a user would
   naturally use other words. A result counts as relevant if it carries that
   label. Metrics: precision@10 (share of the top 10 that are relevant) and
   recall@100 (share of all relevant articles found in the top 100).

2. Known-item search. The headline is removed from 500 random articles and
   used as the query, the article body is indexed. There is exactly one right
   answer. Metrics: MRR@10 (1/rank of the right article, 0 if not in the top
   10) and recall@10.

Results are printed as a table and saved to docs/retrieval_eval.json.
"""
import json
import os
import random
import statistics
import time

from nltk.corpus import reuters

from bm25 import precompute_idf
from dense import DenseIndex
from indexer import build_index_from_rows
from retrieval import bm25_rank, dense_rank, rrf_fuse
from tokenizer import tokenize

TOPIC_QUERIES = {
    "acq": "company takeover bid and merger agreement",
    "earn": "quarterly net profit and earnings per share",
    "money-fx": "central bank intervention in the currency market",
    "grain": "wheat and corn exports",
    "crude": "OPEC oil output and crude prices",
    "trade": "trade deficit and import tariffs",
    "interest": "central bank cuts lending rates",
    "ship": "shipping vessels and port strikes",
    "sugar": "sugar production and white sugar prices",
    "coffee": "coffee export quotas",
    "gold": "gold mine output and bullion",
    "money-supply": "growth of the money supply",
    "gnp": "gross national product and economic growth",
    "cpi": "consumer prices and inflation rate",
    "jobs": "unemployment rate and jobless claims",
    "veg-oil": "palm oil and soybean oil",
    "livestock": "cattle and hog herds",
    "copper": "copper smelter and copper prices",
    "reserves": "foreign exchange reserves",
    "nat-gas": "natural gas pipeline and gas prices",
}


def load_corpus():
    """Same rows and ids as ingest.py: skip empty files, ids start at 1."""
    docs = []
    for fid in reuters.fileids():
        raw = reuters.raw(fid)
        if raw.strip():
            docs.append((fid, raw.strip()))
    return docs


class Retrievers:
    def __init__(self, rows):
        start = time.time()
        self.index = build_index_from_rows(rows)
        self.idf = precompute_idf(self.index["term_doc_freq"], self.index["total_docs"])
        self.dense = DenseIndex().fit([c for _, c in rows], [i for i, _ in rows])
        self.build_s = time.time() - start

    def rank(self, method, query, k):
        if method == "bm25":
            return bm25_rank(tokenize(query), self.index, self.idf, k)
        if method == "dense":
            return dense_rank(query, self.dense, k)
        # Hybrid: fuse deeper lists than we return, so documents ranked
        # moderately by both retrievers can rise to the top.
        depth = max(k, 100)
        return rrf_fuse([self.rank("bm25", query, depth), self.rank("dense", query, depth)], top=k)


METHODS = ["bm25", "dense", "hybrid"]


def topic_eval(docs):
    rows = [(i + 1, content) for i, (_, content) in enumerate(docs)]
    labels = {i + 1: set(reuters.categories(fid)) for i, (fid, _) in enumerate(docs)}
    r = Retrievers(rows)
    out = {}
    for m in METHODS:
        p10, r100 = [], []
        for topic, query in TOPIC_QUERIES.items():
            relevant = {d for d, cats in labels.items() if topic in cats}
            ranked = [d for d, _ in r.rank(m, query, 100)]
            p10.append(sum(d in relevant for d in ranked[:10]) / 10)
            r100.append(sum(d in relevant for d in ranked) / len(relevant))
        out[m] = {"P@10": statistics.mean(p10), "R@100": statistics.mean(r100)}
    return out


def known_item_eval(docs, n=500, seed=0):
    rows, headlines = [], {}
    for i, (_, content) in enumerate(docs):
        lines = content.split("\n", 1)
        body = lines[1] if len(lines) > 1 else ""
        rows.append((i + 1, body))
        headlines[i + 1] = lines[0].strip()
    # Only headlines with at least 3 meaningful words make a fair query.
    eligible = [d for d, h in headlines.items() if len(tokenize(h)) >= 3]
    sample = random.Random(seed).sample(eligible, n)
    r = Retrievers(rows)
    out = {}
    for m in METHODS:
        rr, hit = [], []
        for d in sample:
            ranked = [x for x, _ in r.rank(m, headlines[d].lower(), 10)]
            rank = ranked.index(d) + 1 if d in ranked else None
            rr.append(1 / rank if rank else 0.0)
            hit.append(rank is not None)
        out[m] = {"MRR@10": statistics.mean(rr), "R@10": statistics.mean(hit)}
    return out


def main():
    docs = load_corpus()
    print(f"corpus: {len(docs):,} articles\n")
    topic = topic_eval(docs)
    known = known_item_eval(docs)

    print(f"{'method':<8} {'topic P@10':>11} {'topic R@100':>12} {'known MRR@10':>13} {'known R@10':>11}")
    for m in METHODS:
        print(f"{m:<8} {topic[m]['P@10']:>11.3f} {topic[m]['R@100']:>12.3f} "
              f"{known[m]['MRR@10']:>13.3f} {known[m]['R@10']:>11.3f}")

    os.makedirs("../docs", exist_ok=True)
    with open("../docs/retrieval_eval.json", "w") as f:
        json.dump({"topic_queries": topic, "known_item": known,
                   "n_topics": len(TOPIC_QUERIES), "n_known_item": 500}, f, indent=2)
    print("\nsaved docs/retrieval_eval.json")


if __name__ == "__main__":
    main()
