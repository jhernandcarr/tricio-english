"""Búsqueda semántica de vocabulario en SQLite + numpy.

Embeddings: si sentence-transformers está instalado, se usa MiniLM (cacheado).
Si no, un vector hash determinista (fallback) para que la búsqueda funcione
desde el primer arranque sin descargas. Los vectores se guardan como JSON.
"""
from __future__ import annotations

import hashlib
import math
import threading
from typing import Optional

import numpy as np
from sqlmodel import Session, select

from ..db import VocabItem

_EMB_DIM = 256          # dimensión del fallback hash
_st_model = None        # SentenceTransformer (si disponible)
_st_lock = threading.Lock()
_st_failed = False


def _hash_embedding(text: str, dim: int = _EMB_DIM) -> list[float]:
    """Embedding determinista basado en hashes de n-gramas. Sin descargas."""
    text = text.lower().strip()
    if not text:
        return [0.0] * dim
    vec = np.zeros(dim, dtype=np.float64)
    tokens = text.replace("/", " ").replace("-", " ").split()
    # Tokens y bigramas
    grams = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
    for g in grams:
        h = hashlib.md5(g.encode("utf-8")).digest()
        # Dos buckets por hash, signo alterno: reduce colisiones y descorrelaciona.
        for i in range(0, 8, 2):
            idx = int.from_bytes(h[i:i + 2], "little") % dim
            sign = 1.0 if h[i + 1] & 1 else -1.0
            vec[idx] += sign
    norm = math.sqrt(float((vec * vec).sum())) or 1.0
    return (vec / norm).astype(np.float32).tolist()


def _try_load_st():
    global _st_model, _st_failed
    if _st_model is not None or _st_failed:
        return _st_model
    with _st_lock:
        if _st_model is not None or _st_failed:
            return _st_model
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            _st_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        except Exception:
            _st_failed = True
            _st_model = None
    return _st_model


def embed(text: str) -> list[float]:
    """Embedding del texto. Usa MiniLM si existe; si no, hash determinista."""
    model = _try_load_st()
    if model is not None:
        try:
            v = model.encode([text], normalize_embeddings=True)[0]
            return [float(x) for x in v]
        except Exception:
            pass
    return _hash_embedding(text)


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    if va.shape != vb.shape:
        # Si la dimensión no coincide (cambio de backend), devolvemos 0.
        return 0.0
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb)) or 1.0
    return float(np.dot(va, vb) / denom)


def search(session: Session, query: str, k: int = 10) -> list[dict]:
    if not query.strip():
        return []
    q = embed(query)
    rows = session.exec(select(VocabItem)).all()
    scored: list[tuple[float, VocabItem]] = []
    for it in rows:
        scored.append((_cosine(q, it.get_embedding()), it))
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for score, it in scored[:k]:
        out.append({
            "term": it.term,
            "meaning_en": it.meaning_en,
            "example_en": it.example_en,
            "register": it.register,
            "topic_tag": it.topic_tag,
            "score": round(float(score), 4),
        })
    return out


def upsert(session: Session, term: str, meaning_en: str, example_en: str,
           register: str = "neutral", topic_tag: str = "") -> VocabItem:
    """Crea o actualiza una entrada de vocabulario con su embedding."""
    existing: Optional[VocabItem] = session.exec(
        select(VocabItem).where(VocabItem.term == term)
    ).first()
    if existing is None:
        existing = VocabItem(term=term, meaning_en=meaning_en, example_en=example_en,
                             register=register, topic_tag=topic_tag)
    else:
        existing.meaning_en = meaning_en
        existing.example_en = example_en
        existing.register = register
        existing.topic_tag = topic_tag
    text_for_embed = f"{term}. {meaning_en}. {example_en}"
    existing.set_embedding(embed(text_for_embed))
    session.add(existing)
    session.commit()
    session.refresh(existing)
    return existing
