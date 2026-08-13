"""Deterministic fallbacks so a dead network never breaks the flow.

Every external call (OpenRouter, ElevenLabs, backend) goes through guard():
run fn(), and if it raises or times out, return the fallback and log — never
propagate a network error onto the demo path.
"""
import time


class Deadline:
    """Tiny stopwatch for asserting the '<2s' consent-mute requirement, etc."""
    def __init__(self):
        self.t0 = time.monotonic()

    def elapsed(self) -> float:
        return time.monotonic() - self.t0


def guard(fn, fallback, label="call", on_fail=None):
    """Run fn(); on ANY exception return fallback (or on_fail(exc))."""
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 — that's the point
        print(f"[resilience] {label} failed ({type(e).__name__}: {e}); using fallback")
        if on_fail is not None:
            return on_fail(e)
        return fallback
