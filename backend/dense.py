"""Dense (semantic) retrieval with Latent Semantic Analysis.

BM25 only matches documents that share the query's exact words (after
stemming). A query for "company takeover" misses an article that only says
"acquisition". LSA addresses this vocabulary mismatch:

1. Build a TF-IDF matrix: one row per document, one column per word.
2. Factor it with truncated SVD into `dims` latent dimensions. Words that
   tend to appear in the same documents ("takeover", "acquire", "merger")
   end up pointing in similar directions.
3. Each document becomes a short dense vector. A query is projected the same
   way, and documents are ranked by cosine similarity.

LSA runs fully offline with scikit-learn and needs no model download. Neural
sentence embeddings would usually do better, and this class can be swapped
for one without touching the hybrid retrieval code.
"""
import pickle

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from tokenizer import tokenize


class DenseIndex:
    def __init__(self, dims: int = 256, seed: int = 0):
        self.dims = dims
        self.seed = seed
        self.vectorizer = None
        self.svd = None
        self.doc_vectors = None  # (n_docs, dims), each row has unit length
        self.doc_ids = None      # row number -> doc id

    def fit(self, texts, doc_ids):
        # Same tokenizer as the inverted index (lowercase, stopwords removed,
        # Porter-stemmed), so both retrievers see the same words.
        self.vectorizer = TfidfVectorizer(
            tokenizer=tokenize, lowercase=False, token_pattern=None,
            sublinear_tf=True,  # 1 + log(tf): ten mentions is not ten times the evidence
            min_df=2,           # words in only one document carry no co-occurrence signal
        )
        tfidf = self.vectorizer.fit_transform(texts)  # ValueError if no word appears twice
        dims = min(self.dims, tfidf.shape[1] - 1, tfidf.shape[0] - 1)
        if dims < 1:
            raise ValueError("corpus too small for a dense index")
        self.svd = TruncatedSVD(n_components=dims, random_state=self.seed)
        self.doc_vectors = normalize(self.svd.fit_transform(tfidf)).astype(np.float32)
        self.doc_ids = np.asarray(doc_ids)
        self.dims = dims
        return self

    def embed(self, text: str) -> np.ndarray:
        vec = self.svd.transform(self.vectorizer.transform([text]))
        return normalize(vec)[0].astype(np.float32)

    def search(self, text: str, k: int = 10):
        """Top-k (doc_id, cosine similarity), best first. Empty if the query
        has no words the index knows."""
        q = self.embed(text)
        if not np.any(q):
            return []
        sims = self.doc_vectors @ q  # unit vectors, so dot product = cosine
        k = min(k, len(sims))
        top = np.argpartition(-sims, k - 1)[:k]  # top k in O(n), then sort only those
        top = top[np.argsort(-sims[top])]
        return [(int(self.doc_ids[i]), float(sims[i])) for i in top]

    def save(self, path: str):
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path: str) -> "DenseIndex":
        with open(path, "rb") as f:
            return pickle.load(f)
