"""Async bounded event bus for runtime state transitions and safety events."""

from __future__ import annotations

import asyncio
import contextlib
from collections import deque
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class RuntimeEvent(BaseModel):
    """Structured runtime or safety event frame."""

    protocol_version: str = "1.0.0"
    sequence: int
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    category: str
    severity: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class EventBus:
    """Bounded async pub/sub event bus with history ring buffer."""

    def __init__(self, history_size: int = 128) -> None:
        self._sequence = 0
        self._history: deque[RuntimeEvent] = deque(maxlen=history_size)
        self._subscribers: set[asyncio.Queue[RuntimeEvent]] = set()

    def publish(
        self,
        *,
        category: str,
        severity: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> RuntimeEvent:
        """Publish an event without blocking slow subscribers."""
        self._sequence += 1
        event = RuntimeEvent(
            sequence=self._sequence,
            category=category,
            severity=severity,
            message=message,
            details=details or {},
        )
        self._history.append(event)

        for queue in list(self._subscribers):
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(event)
        return event

    def recent(self, limit: int = 50) -> list[RuntimeEvent]:
        return list(self._history)[-limit:]

    def subscribe(self, maxsize: int = 64) -> asyncio.Queue[RuntimeEvent]:
        queue: asyncio.Queue[RuntimeEvent] = asyncio.Queue(maxsize=maxsize)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[RuntimeEvent]) -> None:
        self._subscribers.discard(queue)
