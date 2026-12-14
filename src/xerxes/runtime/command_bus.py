"""Centralized command arbitration, ownership, and stale-command rejection."""

from __future__ import annotations

import time
from dataclasses import dataclass

from pydantic import BaseModel


class CommandRejectedError(RuntimeError):
    """Raised when a command fails ownership, staleness, or sequence validation."""


@dataclass
class ControlLease:
    """Tracks the single active control-plane owner."""

    owner_id: str
    acquired_monotonic: float
    last_sequence: int = 0


class CommandEnvelope(BaseModel):
    """Versioned inbound command envelope."""

    protocol_version: str = "1.0.0"
    owner_id: str
    sequence: int
    sent_timestamp_ms: int
    command: str


class CommandBus:
    """Enforces exclusive control ownership and rejects stale or out-of-order commands."""

    def __init__(self, *, stale_max_age_ms: int = 250, lease_ttl_s: float = 15.0) -> None:
        self._stale_max_age_ms = stale_max_age_ms
        self._lease_ttl_s = lease_ttl_s
        self._lease: ControlLease | None = None

    @property
    def active_owner(self) -> str | None:
        if self._lease is None:
            return None
        if (time.monotonic() - self._lease.acquired_monotonic) > self._lease_ttl_s:
            self._lease = None
            return None
        return self._lease.owner_id

    def acquire_ownership(self, owner_id: str) -> ControlLease:
        current = self.active_owner
        if current is not None and current != owner_id:
            raise CommandRejectedError(
                f"Control ownership currently held by '{current}'; release before claiming."
            )
        now = time.monotonic()
        if self._lease is None or self._lease.owner_id != owner_id:
            self._lease = ControlLease(owner_id=owner_id, acquired_monotonic=now, last_sequence=0)
        else:
            self._lease.acquired_monotonic = now
        return self._lease

    def release_ownership(self, owner_id: str) -> None:
        if self._lease is not None and self._lease.owner_id == owner_id:
            self._lease = None

    def validate_command(self, envelope: CommandEnvelope) -> None:
        """Validate ownership, sequence monotonicity, and timestamp freshness."""
        now_ms = int(time.time() * 1000)
        age_ms = abs(now_ms - envelope.sent_timestamp_ms)
        if age_ms > self._stale_max_age_ms:
            raise CommandRejectedError(
                f"Stale command rejected (age {age_ms}ms > {self._stale_max_age_ms}ms)"
            )

        owner = self.active_owner
        if owner is not None and owner != envelope.owner_id:
            raise CommandRejectedError(
                f"Control owned by '{owner}', rejecting command from '{envelope.owner_id}'"
            )

        lease = self.acquire_ownership(envelope.owner_id)
        if envelope.sequence <= lease.last_sequence:
            raise CommandRejectedError(
                f"Out-of-order sequence {envelope.sequence} <= {lease.last_sequence}"
            )
        lease.last_sequence = envelope.sequence
        lease.acquired_monotonic = time.monotonic()
