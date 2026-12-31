"""Answer a question from retrieved articles, citing the sources.

Two modes:

llm         - If GROQ_API_KEY is set, the top articles are sent to an LLM
              with numbered sources and the instruction to answer only from
              them and cite each claim as [n]. Citations in the reply are then
              checked: a number that is not one of the sources is removed and
              reported, so the UI never links to a source that does not exist.

extractive  - With no key, or if the LLM call fails, the answer is built
              from the sources' own sentences: each sentence is scored by the
              IDF of the query words it contains, and the best few are
              returned with their [n]. Nothing is generated, so nothing can be
              made up, but the answer reads as quotes rather than prose.
"""
import os
import re

from tokenizer import tokenize

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_SOURCE_CHARS = 1500  # Reuters articles are short; cap keeps the prompt small

# Reuters writes "U.S.", "Corp.", "Inc." constantly. A naive split on ". "
# would cut sentences there.
_ABBREV = re.compile(r"(?:\b[A-Z]\.)+$|\b(?:Corp|Inc|Co|Ltd|Mr|Mrs|Dr|St|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|vs|No)\.$")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", text)
    sentences, buf = [], ""
    for piece in pieces:
        buf = f"{buf} {piece}".strip() if buf else piece
        if not _ABBREV.search(buf):
            sentences.append(buf)
            buf = ""
    if buf:
        sentences.append(buf)
    return sentences


def strip_headline(content: str) -> str:
    """Drop the all-caps headline, which can run over several lines."""
    lines = content.split("\n")
    i = 0
    while i < len(lines) and not re.search(r"[a-z]", lines[i]):
        i += 1
    return "\n".join(lines[i:])


def extractive_answer(question: str, sources: list[dict], idf: dict, max_sentences: int = 3) -> str:
    """Pick the sentences that best cover the question's words."""
    q_terms = set(tokenize(question))
    scored = []
    for n, src in enumerate(sources, start=1):
        body = strip_headline(src["content"])
        for pos, sent in enumerate(split_sentences(body)):
            terms = set(tokenize(sent))
            score = sum(idf.get(t, 0.0) for t in q_terms & terms)
            if score > 0:
                # Small bonus for early sentences: news leads with the key fact.
                scored.append((score + 0.1 / (pos + 1), n, sent))
    scored.sort(key=lambda x: -x[0])
    picked, seen = [], set()
    for _, n, sent in scored:
        if sent not in seen:
            seen.add(sent)
            picked.append(f"{sent} [{n}]")
        if len(picked) == max_sentences:
            break
    return " ".join(picked) if picked else "None of the retrieved articles answer this question."


def build_prompt(question: str, sources: list[dict]) -> list[dict]:
    blocks = [
        f"[{n}] {src['title']}\n{src['content'][:MAX_SOURCE_CHARS]}"
        for n, src in enumerate(sources, start=1)
    ]
    system = (
        "You answer questions using ONLY the numbered news articles provided. "
        "Cite every claim with the article number in square brackets, like [2]. "
        "If the articles do not contain the answer, say so. Do not use outside knowledge. "
        "Keep the answer under 120 words."
    )
    user = "Articles:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def check_citations(text: str, n_sources: int) -> tuple[str, list[int]]:
    """Remove citations that point at a source that does not exist."""
    invalid = sorted({int(m) for m in re.findall(r"\[(\d+)\]", text) if not 1 <= int(m) <= n_sources})
    if invalid:
        text = re.sub(r"\s?\[(\d+)\]", lambda m: m.group(0) if 1 <= int(m.group(1)) <= n_sources else "", text)
    return text, invalid


def llm_answer(question, sources, api_key, model=None, post=None, timeout=30.0):
    """Call Groq's OpenAI-compatible chat endpoint. `post` can be swapped for
    a fake in tests so no network call is made."""
    if post is None:
        import httpx
        post = httpx.post
    resp = post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model or DEFAULT_MODEL, "messages": build_prompt(question, sources),
              "temperature": 0.0, "max_tokens": 400},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def answer(question: str, sources: list[dict], idf: dict, post=None) -> dict:
    api_key = os.getenv("GROQ_API_KEY")
    if api_key and sources:
        try:
            text = llm_answer(question, sources, api_key, os.getenv("GROQ_MODEL"), post=post)
            text, invalid = check_citations(text, len(sources))
            return {"mode": "llm", "answer": text, "invalid_citations": invalid,
                    "cited": bool(re.search(r"\[\d+\]", text))}
        except Exception as exc:  # network error, bad key, rate limit: fall back
            fallback_reason = f"{type(exc).__name__}"
    else:
        fallback_reason = "no GROQ_API_KEY" if sources else "no sources"
    text = extractive_answer(question, sources, idf)
    return {"mode": "extractive", "answer": text, "invalid_citations": [],
            "cited": bool(re.search(r"\[\d+\]", text)), "fallback_reason": fallback_reason}
