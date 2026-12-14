"""Native WebSocket channel streaming helper with heartbeats and backpressure."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from xerxes import PROTOCOL_VERSION
from xerxes.transport.serialization.codec import TransportCodec, select_codec


async def send_encoded(
    websocket: WebSocket,
    codec: TransportCodec,
    payload: dict[str, Any],
) -> None:
    """Send text or binary WebSocket payload depending on active codec."""
    encoded = codec.encode(payload)
    if isinstance(encoded, bytes):
        await websocket.send_bytes(encoded)
    else:
        await websocket.send_text(encoded)


async def stream_queue_over_websocket(
    websocket: WebSocket,
    queue: asyncio.Queue[dict[str, Any]],
    *,
    channel: str,
    encoding: str = "json",
    heartbeat_interval_s: float = 2.0,
) -> None:
    """Stream bounded queue messages to a WebSocket client with periodic heartbeats."""
    codec = select_codec(encoding)
    heartbeat_seq = 0

    async def _drain_inbound() -> None:
        try:
            while True:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await send_encoded(
                        websocket,
                        codec,
                        {
                            "type": "pong",
                            "channel": channel,
                            "protocol_version": PROTOCOL_VERSION,
                            "timestamp_utc": datetime.now(UTC).isoformat(),
                        },
                    )
        except WebSocketDisconnect:
            pass

    inbound_task = asyncio.create_task(_drain_inbound())
    try:
        while not inbound_task.done():
            get_task: asyncio.Task[dict[str, Any]] = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait(
                {get_task, inbound_task},
                timeout=heartbeat_interval_s,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if inbound_task in done:
                get_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await get_task
                break
            if get_task in done:
                await send_encoded(websocket, codec, get_task.result())
            else:
                get_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await get_task
                heartbeat_seq += 1
                await send_encoded(
                    websocket,
                    codec,
                    {
                        "type": "heartbeat",
                        "channel": channel,
                        "protocol_version": PROTOCOL_VERSION,
                        "sequence": heartbeat_seq,
                        "timestamp_utc": datetime.now(UTC).isoformat(),
                    },
                )
    except WebSocketDisconnect:
        pass
    finally:
        inbound_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await inbound_task
