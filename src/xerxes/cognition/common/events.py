from collections import deque
from contextvars import ContextVar
from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, Field

from xerxes.runtime.event_bus import EventBus

correlation = ContextVar("correlation", default="")


def uid() -> str:
    return str(uuid4())


class Event(BaseModel):
    event_id: str = Field(default_factory=uid)
    event_type: str
    source: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    correlation_id: str = Field(default_factory=lambda: correlation.get() or uid())
    schema_version: str = "1.0"
    payload: dict[str, str | bool | int]


class Events:
    def __init__(self, bus: EventBus):
        self.bus = bus
        self.recent: deque[Event] = deque(maxlen=100)

    def emit(self, source: str, kind: str, **payload: str | bool | int) -> None:
        e = Event(source=source, event_type=kind, payload=payload)
        self.recent.appendleft(e)
        self.bus.publish(
            category=kind,
            severity="warning" if kind.endswith("failed") else "info",
            message=kind,
            details=e.model_dump(mode="json"),
        )
