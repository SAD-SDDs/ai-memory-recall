#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline semantic candidate channel for evidence retrieval.

Local-only TF-IDF(char 1-2) + TruncatedSVD LSA over the section set being judged.
It never calls the network and never replaces the lexical ranker: callers may use
the returned section indices as *additional* candidates, and keep the existing
score weights/thresholds untouched.
"""

import hashlib

_CACHE = {}
_MAX_CACHE = 4


def _sid(s):
    return s.get("id") or (str(s.get("title", "")) + "\0" + str(s.get("text", ""))[:80])


def _fingerprint(sections):
    h = hashlib.sha1()
    for s in sections:
        h.update(str(_sid(s)).encode("utf-8", "ignore"))
        h.update(b"\0")
        h.update(str(s.get("title", "")).encode("utf-8", "ignore"))
        h.update(b"\0")
        h.update(str(s.get("text", "")).encode("utf-8", "ignore"))
        h.update(b"\n")
    return h.hexdigest()


def _build(sections):
    try:
        import numpy as np
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
    except Exception:
        return None
    docs = [((str(s.get("title", "")) + "\n" + str(s.get("text", ""))).strip()) for s in sections]
    if sum(1 for d in docs if d) < 8:
        return None
    try:
        vec = TfidfVectorizer(
            analyzer="char",
            ngram_range=(1, 2),
            min_df=2,
            max_features=30000,
        )
        X = vec.fit_transform(docs)
    except Exception:
        return None
    if X.shape[0] < 3 or X.shape[1] < 3:
        return None
    n_components = min(80, X.shape[0] - 1, X.shape[1] - 1)
    if n_components < 1:
        return None
    try:
        svd = TruncatedSVD(n_components=n_components, random_state=0, n_iter=10)
        Z = np.asarray(svd.fit_transform(X), dtype="float64")
    except Exception:
        return None
    norms = np.linalg.norm(Z, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    Z = Z / norms
    return (vec, svd, Z)


def rank_sections(question, sections, top_k=8):
    """Return [(section_index_in_sections, cosine_score), ...], best first.

    Returns [] when the corpus is too small, dependencies are unavailable, or the
    question has no known character n-grams. Never raises for optional deps.
    """
    if not question or not sections or len(sections) < 8:
        return []
    key = _fingerprint(sections)
    model = _CACHE.get(key)
    if model is None:
        model = _build(sections)
        if model is None:
            return []
        if len(_CACHE) >= _MAX_CACHE:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = model
    vec, svd, Z = model
    try:
        import numpy as np
        q = vec.transform([question])
        qz = np.asarray(svd.transform(q), dtype="float64").ravel()
        n = float(np.linalg.norm(qz))
        if not n:
            return []
        qz = qz / n
        sims = Z.dot(qz)
        order = np.argsort(-sims)
        k = max(1, int(top_k))
        return [(int(i), float(sims[i])) for i in order[:k]]
    except Exception:
        return []
