"""Versioned transport serialization codecs (JSON default, MessagePack binary option)."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any

import msgpack


class TransportCodec(ABC):
    """Abstract payload codec allowing JSON <-> MessagePack switching without logic changes."""

    encoding_name: str
    is_binary: bool

    @abstractmethod
    def encode(self, payload: dict[str, Any]) -> str | bytes:
        """Serialize a message dictionary."""

    @abstractmethod
    def decode(self, raw: str | bytes) -> dict[str, Any]:
        """Deserialize a message dictionary."""


class JsonTransportCodec(TransportCodec):
    """Human-readable JSON transport codec used as the Phase 1 default."""

    encoding_name = "json"
    is_binary = False

    def encode(self, payload: dict[str, Any]) -> str:
        return json.dumps(payload, default=str)

    def decode(self, raw: str | bytes) -> dict[str, Any]:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object frame")
        return parsed


class MsgPackTransportCodec(TransportCodec):
    """Compact binary MessagePack transport codec for future high-rate telemetry."""

    encoding_name = "msgpack"
    is_binary = True

    def encode(self, payload: dict[str, Any]) -> bytes:
        encoded: bytes = msgpack.packb(payload, use_bin_type=True)
        return encoded

    def decode(self, raw: str | bytes) -> dict[str, Any]:
        raw_bytes = raw.encode("utf-8") if isinstance(raw, str) else raw
        parsed = msgpack.unpackb(raw_bytes, raw=False)
        if not isinstance(parsed, dict):
            raise ValueError("Expected MessagePack map frame")
        return parsed


def select_codec(encoding: str = "json") -> TransportCodec:
    """Return the requested TransportCodec (`json` or `msgpack`)."""
    normalized = encoding.strip().lower()
    if normalized == "msgpack":
        return MsgPackTransportCodec()
    if normalized == "json":
        return JsonTransportCodec()
    raise ValueError(f"Unsupported transport encoding: {encoding}")
