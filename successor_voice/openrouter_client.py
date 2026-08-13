"""Thin OpenRouter chat wrapper (OpenAI-compatible).

Used for three roles with two+ distinct models: interviewer, extractor,
validator. Keeping them on different models is what makes the validator gate
an independent second opinion, not the same model grading its own work.
"""
import json
from openai import OpenAI
from . import config

_client = None


def _client_():
    global _client
    if _client is None:
        config.require("OPENROUTER_API_KEY", config.OPENROUTER_API_KEY)
        _client = OpenAI(
            api_key=config.OPENROUTER_API_KEY,
            base_url=config.OPENROUTER_BASE_URL,
            default_headers={
                "HTTP-Referer": "https://successor.hackathon",
                "X-Title": "Successor",
            },
        )
    return _client


def chat(model: str, system: str, user: str, temperature: float = 0.3) -> str:
    # Hard timeout so a dead venue network can't hang the interview. Callers
    # wrap this in resilience.guard() with a deterministic template fallback.
    resp = _client_().chat.completions.create(
        model=model,
        temperature=temperature,
        timeout=config.OPENROUTER_TIMEOUT,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content.strip()


def chat_json(model: str, system: str, user: str, temperature: float = 0.2) -> dict:
    """Chat that must return a JSON object. Robust to code-fenced replies."""
    raw = chat(
        model,
        system + "\n\nRespond with ONLY a valid JSON object. No prose, no code fences.",
        user,
        temperature,
    )
    return _loads(raw)


def _loads(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip().rstrip("`").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            return json.loads(raw[start:end + 1])
        raise
