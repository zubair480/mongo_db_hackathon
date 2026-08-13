"""
db/embeddings.py — one embedding function used by BOTH seed.py and hybrid.py.

Must be identical at seed-time and query-time or vector search is meaningless.

Primary: Fireworks AI embeddings (OpenAI-compatible endpoint) — real semantic
embeddings, no local torch/transformers. Set FIREWORKS_API_KEY. Default model
nomic-embed-text-v1.5 (768-dim); override with FIREWORKS_EMBED_MODEL.
Fallback: a deterministic hashed bag-of-words vector (same 768 dims) so the
system still runs if the key is missing. Keep the Atlas vector index at EMBED_DIM.
"""

from __future__ import annotations

import hashlib
import math
import os
import re

EMBED_DIM = 768  # nomic-embed-text-v1.5 dimension; keep the vector index in sync.
FIREWORKS_BASE = "https://api.fireworks.ai/inference/v1"
FIREWORKS_MODEL = os.getenv("FIREWORKS_EMBED_MODEL", "nomic-ai/nomic-embed-text-v1.5")

_TOKEN = re.compile(r"[a-z0-9]+")


def _hashed_embedding(text: str) -> list[float]:
    """Deterministic, normalized vector. Same text -> same vector, always."""
    vec = [0.0] * EMBED_DIM
    tokens = _TOKEN.findall(text.lower())
    for tok in tokens:
        for salt in (b"a", b"b"):
            h = hashlib.blake2b(tok.encode() + salt, digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % EMBED_DIM
            sign = 1.0 if h[4] & 1 else -1.0
            vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


_client = None


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI  # lazy import; OpenAI-compatible client

        _client = OpenAI(base_url=FIREWORKS_BASE, api_key=os.environ["FIREWORKS_API_KEY"])
    return _client


# nomic-embed-text-v1.5 needs an asymmetric task prefix for good retrieval:
# documents are stored with one prefix, queries embedded with another.
_PREFIX = {"query": "search_query: ", "document": "search_document: "}


def _fireworks_embedding(text: str) -> list[float]:
    resp = _get_client().embeddings.create(model=FIREWORKS_MODEL, input=text)
    return resp.data[0].embedding


def embed(text: str, kind: str = "query") -> list[float]:
    """kind='document' when embedding stored procedures, 'query' at search time."""
    if os.getenv("FIREWORKS_API_KEY"):
        try:
            return _fireworks_embedding(_PREFIX.get(kind, "") + text)
        except Exception as e:
            print(f"[embeddings] Fireworks call failed, using hashed fallback: {e}")
    return _hashed_embedding(text)  # hashed ignores the prefix (raw text)


def using_real_embeddings() -> bool:
    return bool(os.getenv("FIREWORKS_API_KEY"))
