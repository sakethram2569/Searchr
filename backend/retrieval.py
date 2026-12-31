"""Ranking functions shared by the /ask endpoint and the offline evaluation.

bm25_rank   - lexical ranking over the inverted index
dense_rank  - semantic ranking with the LSA index (dense.py)
rrf_fuse    - Reciprocal Rank Fusion of several rankings into one
"""
import heapq

from bm25 import score_document


def bm25_rank(query_terms, index, idf, k=10):
    """Rank documents containing ANY query term by BM25.

    /search requires all words (AND) because users type keywords. /ask takes
    natural-language questions ("what happened to coffee export quotas?"),
    where demanding every word would miss good documents, so this uses OR
    and lets BM25 order them.
    """
    inverted_index = index["inverted_index"]
    terms = [t for t in dict.fromkeys(query_terms) if t in inverted_index]
    if not terms:
        return []
    postings_by_term = {t: {p["doc_id"]: p for p in inverted_index[t]} for t in terms}
    candidates = set().union(*(postings_by_term[t].keys() for t in terms))
    doc_lengths, avg_dl = index["doc_lengths"], index["avg_dl"]
    scores = (
        (doc_id, score_document(terms, doc_id, doc_lengths[doc_id], avg_dl, postings_by_term, idf))
        for doc_id in candidates
    )
    return heapq.nlargest(k, scores, key=lambda x: x[1])


def dense_rank(text, dense, k=10):
    return dense.search(text, k) if dense is not None else []


def rrf_fuse(rankings, k=60, top=10):
    """Reciprocal Rank Fusion (Cormack, Clarke and Buettcher, 2009).

    Each document scores sum(1 / (k + rank)) over the rankings it appears
    in, with rank starting at 1. Only ranks are used, never raw scores, so
    BM25 scores (unbounded) and cosine similarities (-1 to 1) can be combined
    without any normalisation. k = 60 is the constant from the paper: it damps
    the gap between rank 1 and rank 2 so one ranker cannot dominate.
    """
    fused = {}
    for ranking in rankings:
        for rank, (doc_id, _) in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    return heapq.nlargest(top, fused.items(), key=lambda x: x[1])
