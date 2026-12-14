"""Protocol and serialization contract tests."""

from __future__ import annotations

import pytest

from xerxes import PROTOCOL_VERSION
from xerxes.transport.serialization.codec import select_codec


@pytest.mark.protocol
@pytest.mark.parametrize("encoding", ["json", "msgpack"])
def test_transport_codec_roundtrip(encoding: str) -> None:
    codec = select_codec(encoding)
    frame = {
        "type": "telemetry",
        "protocol_version": PROTOCOL_VERSION,
        "sequence": 42,
        "simulated": True,
        "robot_state": "DISARMED",
    }
    encoded = codec.encode(frame)
    decoded = codec.decode(encoded)
    assert decoded == frame
