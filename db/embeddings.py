"""
db/embeddings.py — one embedding function used by BOTH seed.py and hybrid.py.

Must be deterministic and identical at seed-time and query-time or vector search
is meaningless. If OPENAI_API_KEY is set we use text-embedding-3-small (1536).
Otherwise we fall back to a deterministic hashed bag-of-words vector so the whole
system runs OFFLINE with zero API keys — critical for a hackathon demo.
"""

from __future__ import annotations

import hashlib
import math
import os
import re

EMBED_DIM = 1536  # text-embedding-3-small dimension; keep index in sync.

_TOKEN = re.compile(r"[a-z0-9]+")


def _hashed_embedding(text: str) -> list[float]:
    """Deterministic, normalized vector. Same text -> same vector, always."""
    vec = [0.0] * EMBED_DIM
    tokens = _TOKEN.findall(text.lower())
    for tok in tokens:
        # Two hashes per token -> denser signal, sign from a third.
        for salt in (b"a", b"b"):
            h = hashlib.blake2b(tok.encode() + salt, digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % EMBED_DIM
            sign = 1.0 if h[4] & 1 else -1.0
            vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


_openai_client = None


def _openai_embedding(text: str) -> list[float]:
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI  # lazy import

        _openai_client = OpenAI()
    resp = _openai_client.embeddings.create(
        model="text-embedding-3-small", input=text
    )
    return resp.data[0].embedding


def embed(text: str) -> list[float]:
    if os.getenv("OPENAI_API_KEY"):
        try:
            return _openai_embedding(text)
        except Exception:
            # Never let a flaky API key break the demo.
            pass
    return _hashed_embedding(text)


def using_real_embeddings() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))
