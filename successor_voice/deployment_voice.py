"""Deployment voice — answers spoken in the cloned engineer's voice, with
spoken attribution, gated by consent.

Attribution example (spoken before the answer):
    "Ray, captured March 2024, this worked seven of eight times."

Consent gate:
    - consent active   -> speak in engineer's cloned voice, with attribution
    - consent revoked  -> voice is MUTED, text answer still returned in full
"""
from dataclasses import dataclass
from typing import Optional

from . import config
from . import elevenlabs_client as el
from .resilience import guard


@dataclass
class SpokenAnswer:
    text: str                 # always present
    attribution: str          # the spoken credit line
    audio: Optional[bytes]    # None when voice is muted (revoked / no rights)
    muted_reason: str = ""    # why audio is None, if it is


def build_attribution(source_engineer, captured_at, success_rate) -> str:
    """'Ray, captured March 2024, this worked seven of eight times.'"""
    parts = [source_engineer.capitalize() if source_engineer else "A prior engineer"]
    if captured_at:
        parts.append(f"captured {captured_at}")
    if success_rate:
        parts.append(f"this worked {success_rate}")
    return ", ".join(parts) + "."


def deliver(answer_text, procedure, consent_ledger) -> SpokenAnswer:
    """Turn a retrieved answer into a spoken, attributed, consent-checked reply.

    `procedure` is the ProcedureDoc (or dict) the answer came from — we read
    source_engineer / captured_at / success_rate off it for attribution.
    """
    src = _get(procedure, "source_engineer")
    attribution = build_attribution(
        src, _get(procedure, "captured_at"), _get(procedure, "success_rate"),
    )
    spoken = f"{attribution} {answer_text}"

    rec = consent_ledger.get(src)
    if not rec or not rec.can_speak():
        reason = ("no consent on file" if not rec else
                  "voice consent revoked" if rec.revoked else "voice rights not granted")
        return SpokenAnswer(text=spoken, attribution=attribution,
                            audio=None, muted_reason=reason)

    voice_id = rec.voice_id or config.ENGINEER_VOICE_ID
    # Phase 3: if the voice service is unreachable, DELIVER TEXT — never crash
    # the workstation. Consent is fine; the network isn't.
    audio = guard(lambda: el.synthesize(spoken, voice_id), None,
                  label="tts(deployment)")
    if audio is None:
        return SpokenAnswer(text=spoken, attribution=attribution, audio=None,
                            muted_reason="voice service unreachable (text delivered)")
    return SpokenAnswer(text=spoken, attribution=attribution, audio=audio)


def _get(obj, key):
    if obj is None:
        return ""
    if isinstance(obj, dict):
        return obj.get(key, "")
    return getattr(obj, key, "")
