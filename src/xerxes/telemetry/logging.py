"""Structured non-blocking logging and live log buffer for Xerxes."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import queue
from collections import deque
from collections.abc import MutableMapping
from dataclasses import dataclass
from datetime import UTC, datetime
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler
from pathlib import Path
from typing import Any

import structlog

SENSITIVE_KEYS = frozenset(
    {"token", "password", "secret", "authorization", "api_key", "bearer", "credential"}
)


def _redact_sensitive(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Redact credentials, tokens, or secrets from structured log fields."""
    for key in list(event_dict.keys()):
        lowered = key.lower()
        if any(marker in lowered for marker in SENSITIVE_KEYS):
            event_dict[key] = "[REDACTED]"
    return event_dict


@dataclass(frozen=True)
class LogRecordEntry:
    """Normalized log entry emitted to live log WebSocket subscribers."""

    sequence: int
    timestamp_utc: str
    level: str
    logger: str
    event: str
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "timestamp_utc": self.timestamp_utc,
            "level": self.level,
            "logger": self.logger,
            "event": self.event,
            "payload": self.payload,
        }


class LogStreamBuffer:
    """Bounded in-memory ring buffer and async fan-out for live logs."""

    def __init__(self, maxlen: int = 256) -> None:
        self._entries: deque[LogRecordEntry] = deque(maxlen=maxlen)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._sequence = 0

    def append_record(self, raw_json_line: str) -> None:
        """Store a parsed log entry and publish it without blocking callers."""
        self._sequence += 1
        try:
            parsed = json.loads(raw_json_line)
            if not isinstance(parsed, dict):
                parsed = {"event": str(parsed)}
        except json.JSONDecodeError:
            parsed = {"event": raw_json_line}

        entry = LogRecordEntry(
            sequence=self._sequence,
            timestamp_utc=str(parsed.get("timestamp") or datetime.now(UTC).isoformat()),
            level=str(parsed.get("level", "info")).upper(),
            logger=str(parsed.get("logger", "xerxes")),
            event=str(parsed.get("event", "")),
            payload=parsed,
        )
        self._entries.append(entry)
        message = entry.to_dict()

        for sub in list(self._subscribers):
            if sub.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    sub.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                sub.put_nowait(message)

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return up to `limit` most recent log entries."""
        items = list(self._entries)[-limit:]
        return [item.to_dict() for item in items]

    def subscribe(self, maxsize: int = 64) -> asyncio.Queue[dict[str, Any]]:
        """Register a bounded queue for live log frames."""
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=maxsize)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        """Unregister a subscriber queue."""
        self._subscribers.discard(q)


class _BufferHandler(logging.Handler):
    """Forwards formatted JSON log records into the live log ring buffer."""

    def __init__(self, stream_buffer: LogStreamBuffer) -> None:
        super().__init__()
        self._buffer = stream_buffer

    def emit(self, record: logging.LogRecord) -> None:
        try:
            formatted = self.format(record)
            self._buffer.append_record(formatted)
        except Exception:
            self.handleError(record)


class LoggingRuntime:
    """Owns the background logging queue listener for clean shutdown."""

    def __init__(self, stream_buffer: LogStreamBuffer, listener: QueueListener | None) -> None:
        self.stream_buffer = stream_buffer
        self._listener = listener

    def shutdown(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None


class _StructlogQueueHandler(QueueHandler):
    """QueueHandler that preserves dict `record.msg` for downstream ProcessorFormatter."""

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        return record


def configure_logging(
    *,
    level: str = "INFO",
    log_format: str = "console",
    log_dir: Path | None = None,
    enable_file: bool = True,
) -> LoggingRuntime:
    """Configure non-blocking structured logging with UTC timestamps and rotation."""
    stream_buffer = LogStreamBuffer(maxlen=256)
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _redact_sensitive,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    console_renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if log_format.lower() == "json"
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    console_formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            console_renderer,
        ],
    )
    json_formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )

    downstream_handlers: list[logging.Handler] = []

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(console_formatter)
    downstream_handlers.append(console_handler)

    buffer_handler = _BufferHandler(stream_buffer)
    buffer_handler.setFormatter(json_formatter)
    downstream_handlers.append(buffer_handler)

    if enable_file and log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "xerxes.log.jsonl",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(json_formatter)
        downstream_handlers.append(file_handler)

    log_queue: queue.Queue[logging.LogRecord] = queue.Queue(maxsize=2048)
    queue_handler = _StructlogQueueHandler(log_queue)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(numeric_level)
    root_logger.addHandler(queue_handler)

    listener = QueueListener(log_queue, *downstream_handlers, respect_handler_level=True)
    listener.start()
    return LoggingRuntime(stream_buffer=stream_buffer, listener=listener)
