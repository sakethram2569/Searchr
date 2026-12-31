"""
Step 9 - FastAPI search endpoints.
Loads the pickled index once at startup, keeps it (and a small Postgres
connection pool) in memory, and serves /search, /autocomplete, /document.
"""
import heapq
import re
import os
import pickle
import time
from contextlib import asynccontextmanager

import psycopg2
from psycopg2 import pool as pg_pool
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from tokenizer import tokenize
from bm25 import precompute_idf, score_document
from boolean_query import union, multi_and, phrase_run_length, subtract, filter_by_exact_phrases
from trie import Trie
from spellcheck import spellcheck_with_distance
from snippet import generate_snippet, highlight_full_content
from query_parser import parse_query
from dense import DenseIndex
from retrieval import bm25_rank, dense_rank, rrf_fuse
from answer import answer as make_answer

load_dotenv()

DB = dict(
    host=os.getenv("DB_HOST"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
)

state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    with open("index.pkl", "rb") as f:
        data = pickle.load(f)

    state["inverted_index"] = data["inverted_index"]
    state["doc_lengths"] = data["doc_lengths"]
    state["total_docs"] = data["total_docs"]
    state["avg_dl"] = data["avg_dl"]
    state["idf"] = precompute_idf(data["term_doc_freq"], data["total_docs"])

    trie = Trie()
    term_display_form = data["term_display_form"]
    for term, df in data["term_doc_freq"].items():
        trie.insert(term, df, term_display_form.get(term, term))
    state["trie"] = trie

    # A second trie over real words ("companies", "coffee") instead of stems,
    # so typos are corrected BEFORE stemming. Words seen only once in the
    # corpus are left out: those are usually typos in the articles themselves
    # ("goverment"), and we must not suggest a typo as a correction.
    if "surface_vocab" in data:
        vocab = data["surface_vocab"]                  # word -> (stem, count)
    else:                                              # older index.pkl
        vocab = {w.lower(): (t, data["term_doc_freq"][t]) for t, w in term_display_form.items()}
    word_trie = Trie()
    word_to_stem = {}
    for word, (stem, count) in vocab.items():
        if count >= 2:
            word_to_stem[word] = stem
            word_trie.insert(word, count, word)
    state["word_trie"] = word_trie
    state["word_to_stem"] = word_to_stem
    state["term_doc_freq"] = data["term_doc_freq"]

    # Dense index for /ask. Optional: without it /ask falls back to BM25 only.
    state["dense"] = DenseIndex.load("dense.pkl") if os.path.exists("dense.pkl") else None

    state["db_pool"] = pg_pool.SimpleConnectionPool(1, 5, **DB)

    print(f"Loaded index: {data['total_docs']} docs, {len(data['inverted_index'])} vocab terms")
    yield
    state["db_pool"].closeall()
    state.clear()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


def resolve_words(text: str) -> tuple[list[str], list[str], bool]:
    """
    Spell-correct the user's raw words (before stemming).
    Returns (stems for searching, words to show the user, changed?).

    - A word that appears at least twice in the corpus is trusted as-is.
    - An unknown word whose stem is NOT in the index gets the closest real
      word within 2 edits ("cofee" -> "coffee").
    - An unknown word whose stem IS in the index ("goverment" stems to
      "gover", which exists) is corrected only if a word 1 edit away is at
      least 10x more common. This stops valid rare words being "corrected".
    """
    inverted_index = state["inverted_index"]
    word_to_stem = state["word_to_stem"]
    df = state["term_doc_freq"]
    stems, shown, changed = [], [], False

    for word in re.findall(r"[a-z]+", text.lower()):
        tokens = tokenize(word)
        if not tokens:              # stopword like "the"
            continue
        stem = tokens[0]

        if word in word_to_stem:    # a real word from the corpus
            stems.append(stem)
            shown.append(word)
            continue

        hit = spellcheck_with_distance(word, state["word_trie"], max_edits=2)
        fix_word = hit[0] if hit else None
        fix_stem = word_to_stem[fix_word] if hit else None

        use_fix = False
        if fix_stem is not None and fix_stem != stem:
            if stem not in inverted_index:
                use_fix = True
            elif hit[1] == 1 and df[fix_stem] >= 10 * df.get(stem, 0):
                use_fix = True

        if use_fix:
            stems.append(fix_stem)
            shown.append(fix_word)
            changed = True
        else:
            stems.append(stem)
            shown.append(word)

    return stems, shown, changed


@app.get("/search")
def search(
    q: str,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=10, ge=1, le=100),
):
    start_time = time.time()
    inverted_index = state["inverted_index"]
    doc_lengths = state["doc_lengths"]
    avg_dl = state["avg_dl"]
    idf = state["idf"]

    parsed = parse_query(q)

    free_terms, free_shown, free_corrected = resolve_words(parsed["free_text"])

    phrase_term_lists = []
    phrase_shown = []
    phrase_corrected = False
    for phrase in parsed["phrases"]:
        terms, shown, changed = resolve_words(phrase)
        phrase_shown.extend(shown)
        if terms:  # a phrase that tokenizes to nothing (e.g. all stopwords) contributes nothing
            phrase_term_lists.append(terms)
        phrase_corrected = phrase_corrected or changed

    # Excluded words are NOT spell-corrected: "-cofee" must not silently
    # turn into "-corp" and remove hundreds of unrelated documents.
    excluded_terms = []
    for word in parsed["excluded"]:
        excluded_terms.extend(tokenize(word))

    # Every word from every phrase counts as a required word too --
    # a doc can't satisfy an exact phrase without containing each word
    # individually first. Deduplicated, order preserved.
    seen = set()
    query_terms = []
    for term in [t for phrase in phrase_term_lists for t in phrase] + free_terms:
        if term not in seen:
            seen.add(term)
            query_terms.append(term)

    corrected = free_corrected or phrase_corrected

    postings_lists = [inverted_index[t] for t in query_terms if t in inverted_index]

    if not postings_lists:
        candidates = []
    else:
        and_result = multi_and(postings_lists) if len(postings_lists) > 1 else postings_lists[0]
        if and_result:
            candidates = and_result
        else:
            # AND found nothing -- fall back to OR rather than showing zero
            # results (standard real-world search UX)
            or_result = postings_lists[0]
            for p in postings_lists[1:]:
                or_result = union(or_result, p)
            candidates = or_result

    # Exclusion is a real, unconditional filter -- unlike the phrase
    # fallback below, if excluding a term empties the result set, that's
    # correct: the user explicitly asked to remove it.
    for term in excluded_terms:
        if term in inverted_index:
            candidates = subtract(candidates, inverted_index[term])

    postings_by_term = {
        t: {p["doc_id"]: p for p in inverted_index.get(t, [])} for t in query_terms
    }

    candidate_ids = {p["doc_id"] for p in candidates}
    bm25_scores = {
        doc_id: score_document(query_terms, doc_id, doc_lengths[doc_id], avg_dl, postings_by_term, idf)
        for doc_id in candidate_ids
    }

    if len(query_terms) >= 2:
        # Phrase-adjacency bonus: squared run length rewards longer
        # consecutive matches more than linearly. Pure addition on top
        # of BM25 -- never replaces it, never filters candidates.
        scores = {
            doc_id: bm25_scores[doc_id] + phrase_run_length(query_terms, doc_id, postings_by_term) ** 2
            for doc_id in candidate_ids
        }
    else:
        scores = bm25_scores

    if phrase_term_lists:
        phrase_matched_ids = filter_by_exact_phrases(candidate_ids, phrase_term_lists, postings_by_term)
        scores = {doc_id: scores[doc_id] for doc_id in phrase_matched_ids}

    # Only the documents up to the end of the requested page are needed,
    # so keep just the top (page * size) instead of sorting every match.
    total = len(scores)
    start_idx = (page - 1) * size
    top = heapq.nlargest(start_idx + size, scores.items(), key=lambda x: x[1])
    page_slice = top[start_idx:start_idx + size]

    conn = state["db_pool"].getconn()
    try:
        cur = conn.cursor()
        # One query for the whole page instead of one query per result.
        # The database may return rows in any order, so put them in a dict
        # and then walk page_slice, which is already in ranked order.
        page_ids = [doc_id for doc_id, _ in page_slice]
        rows = {}
        if page_ids:
            cur.execute(
                "SELECT id, title, content, url FROM documents WHERE id = ANY(%s)",
                (page_ids,),
            )
            rows = {row[0]: row[1:] for row in cur.fetchall()}

        results = []
        for doc_id, score in page_slice:
            title, content, url = rows[doc_id]
            term_positions = {
                t: postings_by_term[t][doc_id]["positions"]
                for t in query_terms if doc_id in postings_by_term[t]
            }
            snippet = generate_snippet(content, term_positions, window_chars=200)
            results.append({
                "id": doc_id, "title": title, "snippet": snippet,
                "score": round(score, 3), "url": url,
            })
        cur.close()
    finally:
        state["db_pool"].putconn(conn)

    elapsed_ms = (time.time() - start_time) * 1000
    return {
        "results": results,
        "total": total,
        "page": page,
        "size": size,
        "time_ms": round(elapsed_ms, 2),
        # Show the user's own words with only the typos replaced
        # ("companies study"), never internal stems ("compani studi")
        "corrected_query": " ".join(phrase_shown + free_shown) if corrected else None,
    }


@app.get("/autocomplete")
def autocomplete(
    prefix: str,
    limit: int = Query(default=8, ge=1, le=50),
):
    suggestions = state["trie"].completions(prefix.lower(), limit=limit)
    return {"suggestions": suggestions}


@app.get("/document/{doc_id}")
def get_document(doc_id: int, q: str = ""):
    conn = state["db_pool"].getconn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT title, content FROM documents WHERE id = %s", (doc_id,))
        row = cur.fetchone()
        cur.close()
    finally:
        state["db_pool"].putconn(conn)
    if not row:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    title, content = row

    if q:
        # Reuse the same query parser /search uses, so quotes and -exclusion
        # in q are handled identically -- excluded words are deliberately
        # left out of highlighting (highlighting a word the user asked to
        # exclude would be confusing, not helpful).
        inverted_index = state["inverted_index"]
        parsed = parse_query(q)
        raw_words = " ".join([parsed["free_text"]] + parsed["phrases"])
        query_terms, _, _ = resolve_words(raw_words)

        term_positions = {}
        for t in set(query_terms):
            posting = next((p for p in inverted_index.get(t, []) if p["doc_id"] == doc_id), None)
            if posting:
                term_positions[t] = posting["positions"]

        content = highlight_full_content(content, term_positions)

    return {"title": title, "content": content}


@app.get("/ask")
def ask(q: str, k: int = Query(default=5, ge=1, le=10)):
    """Answer a natural-language question from the corpus, citing sources.

    Retrieval is hybrid: BM25 and dense (LSA) rankings fused with Reciprocal
    Rank Fusion. On our evaluation (docs/retrieval_eval.json) fusion raised
    precision@10 on topic questions but lowered MRR on exact headline lookup,
    so /search stays BM25-only and only /ask uses fusion.
    """
    start_time = time.time()
    terms, shown, corrected = resolve_words(q)
    question = " ".join(shown) if corrected else q

    depth = 100  # fuse deeper lists than we return
    lexical = bm25_rank(terms, state, state["idf"], depth)
    semantic = dense_rank(question, state.get("dense"), depth)
    # Fuse more than k so there is room to drop duplicates below.
    fused = rrf_fuse([lexical, semantic], top=3 * k) if semantic else lexical[:3 * k]
    candidate_ids = [doc_id for doc_id, _ in fused]

    conn = state["db_pool"].getconn()
    try:
        cur = conn.cursor()
        rows = {}
        if candidate_ids:
            cur.execute("SELECT id, title, content, url FROM documents WHERE id = ANY(%s)", (candidate_ids,))
            rows = {row[0]: row[1:] for row in cur.fetchall()}
        cur.close()
    finally:
        state["db_pool"].putconn(conn)

    # Reuters often ran the same story twice. Keep the first copy of each
    # headline so duplicates do not take up source slots.
    sources, seen_titles = [], set()
    for doc_id in candidate_ids:
        if doc_id not in rows or rows[doc_id][0].lower() in seen_titles:
            continue
        seen_titles.add(rows[doc_id][0].lower())
        title, content, url = rows[doc_id]
        sources.append({"n": len(sources) + 1, "id": doc_id, "title": title, "content": content, "url": url})
        if len(sources) == k:
            break
    result = make_answer(question, sources, state["idf"])
    lexical_rank = {d: r for r, (d, _) in enumerate(lexical, start=1)}
    semantic_rank = {d: r for r, (d, _) in enumerate(semantic, start=1)}
    return {
        **result,
        "question": question,
        "corrected_query": question if corrected else None,
        "sources": [
            {"n": s["n"], "id": s["id"], "title": s["title"], "url": s["url"],
             # Where each retriever ranked this source (None = not in its top 100).
             # Fusion can promote a document neither ranked first.
             "bm25_rank": lexical_rank.get(s["id"]), "dense_rank": semantic_rank.get(s["id"])}
            for s in sources
        ],
        "time_ms": round((time.time() - start_time) * 1000, 2),
    }
