"""Native WebSocket routes for telemetry, control, events, and live logs."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from xerxes import PROTOCOL_VERSION
from xerxes.runtime.command_bus import CommandEnvelope, CommandRejectedError
from xerxes.runtime.orchestrator import RuntimeOrchestrator
from xerxes.safety.states import StopMode
from xerxes.transport.serialization.codec import select_codec
from xerxes.transport.websocket.manager import send_encoded, stream_queue_over_websocket

router = APIRouter()


def _ws_orchestrator(websocket: WebSocket) -> RuntimeOrchestrator:
    orchestrator = getattr(websocket.app.state, "orchestrator", None)
    if not isinstance(orchestrator, RuntimeOrchestrator):
        raise RuntimeError("RuntimeOrchestrator not attached to app state")
    return orchestrator


@router.websocket("/ws/telemetry")
async def ws_telemetry(
    websocket: WebSocket,
    encoding: str = Query(default="json"),
) -> None:
    """Stream bounded 20-30 Hz telemetry frames with heartbeats."""
    orchestrator = _ws_orchestrator(websocket)
    await websocket.accept()
    queue = orchestrator.subscribe_telemetry(maxsize=32)
    try:
        latest = orchestrator.latest_telemetry_packet()
        if latest is not None:
            codec = select_codec(encoding)
            await send_encoded(websocket, codec, latest)
        await stream_queue_over_websocket(
            websocket,
            queue,
            channel="telemetry",
            encoding=encoding,
        )
    finally:
        orchestrator.unsubscribe_telemetry(queue)


@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket) -> None:
    """Stream state transitions and safety events."""
    orchestrator = _ws_orchestrator(websocket)
    await websocket.accept()
    queue = orchestrator.event_bus.subscribe(maxsize=64)
    try:
        for recent_event in orchestrator.event_bus.recent(limit=20):
            await websocket.send_text(recent_event.model_dump_json())

        while True:
            event = await queue.get()
            await websocket.send_text(event.model_dump_json())
    except WebSocketDisconnect:
        pass
    finally:
        orchestrator.event_bus.unsubscribe(queue)


@router.websocket("/ws/logs")
async def ws_logs(websocket: WebSocket) -> None:
    """Stream structured log records from the bounded live log ring buffer."""
    orchestrator = _ws_orchestrator(websocket)
    await websocket.accept()
    queue = orchestrator.log_buffer.subscribe(maxsize=64)
    try:
        for entry in orchestrator.log_buffer.recent(limit=30):
            await websocket.send_text(json.dumps(entry, default=str))

        await stream_queue_over_websocket(
            websocket,
            queue,
            channel="logs",
            encoding="json",
        )
    finally:
        orchestrator.log_buffer.unsubscribe(queue)


@router.websocket("/ws/control")
async def ws_control(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """Exclusive control ownership channel with stale-command rejection."""
    orchestrator = _ws_orchestrator(websocket)
    expected = orchestrator.settings.control_token
    if expected and token != expected:
        await websocket.close(code=4401, reason="Unauthorized control token")
        return

    await websocket.accept()
    owner_id: str | None = None
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                payload = json.loads(raw)
                envelope = CommandEnvelope.model_validate(payload)
                owner_id = envelope.owner_id
                orchestrator.command_bus.validate_command(envelope)
            except (json.JSONDecodeError, ValueError, CommandRejectedError) as exc:
                await websocket.send_json(
                    {
                        "type": "command_ack",
                        "protocol_version": PROTOCOL_VERSION,
                        "accepted": False,
                        "reason": str(exc),
                        "timestamp_utc": datetime.now(UTC).isoformat(),
                    }
                )
                continue

            if envelope.command == "stop":
                new_state = await orchestrator.trigger_stop(
                    StopMode.SOFTWARE_STOP, reason=f"WS control stop by {envelope.owner_id}"
                )
                await websocket.send_json(
                    {
                        "type": "command_ack",
                        "protocol_version": PROTOCOL_VERSION,
                        "accepted": True,
                        "sequence": envelope.sequence,
                        "robot_state": new_state.value,
                    }
                )
            elif envelope.command == "heartbeat":
                await websocket.send_json(
                    {
                        "type": "command_ack",
                        "protocol_version": PROTOCOL_VERSION,
                        "accepted": True,
                        "sequence": envelope.sequence,
                        "robot_state": orchestrator.robot_state.value,
                    }
                )
            else:
                await websocket.send_json(
                    {
                        "type": "command_ack",
                        "protocol_version": PROTOCOL_VERSION,
                        "accepted": False,
                        "sequence": envelope.sequence,
                        "reason": f"Command '{envelope.command}' is not implemented in Phase 1",
                    }
                )
    except WebSocketDisconnect:
        if owner_id is not None:
            orchestrator.command_bus.release_ownership(owner_id)
