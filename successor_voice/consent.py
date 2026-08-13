"""Voice consent records + revocation.

Ethics is part of the pitch, not an afterthought. A cloned voice may only be
used inside the granted scope, and revocation MUTES the voice while keeping the
captured text fully available. Never clone a real, named, non-consenting person.
"""
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class ConsentRecord:
    engineer_id: str
    voice_id: str            # ElevenLabs voice this consent authorizes
    voice_rights: bool       # did they grant cloning at all
    scope: str               # e.g. "line-3 SMT troubleshooting answers only"
    granted_at: str          # ISO date, passed in
    revoked: bool = False
    revoked_at: Optional[str] = None

    def to_dict(self):
        return asdict(self)

    def can_speak(self) -> bool:
        return self.voice_rights and not self.revoked


class ConsentLedger:
    """In-memory ledger. Persist alongside procedures in the real system."""

    def __init__(self):
        self._by_engineer = {}

    def grant(self, engineer_id, voice_id, scope, granted_at, voice_rights=True):
        rec = ConsentRecord(engineer_id, voice_id, voice_rights, scope, granted_at)
        self._by_engineer[engineer_id] = rec
        return rec

    def revoke(self, engineer_id, revoked_at):
        rec = self._by_engineer.get(engineer_id)
        if rec:
            rec.revoked = True
            rec.revoked_at = revoked_at
        return rec

    def get(self, engineer_id) -> Optional[ConsentRecord]:
        return self._by_engineer.get(engineer_id)

    def can_speak(self, engineer_id) -> bool:
        rec = self.get(engineer_id)
        return bool(rec and rec.can_speak())
