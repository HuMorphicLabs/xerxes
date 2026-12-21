import asyncio
from typing import Any

from .common.events import Events
from .common.interfaces import Provider
from .common.schemas import Config, State


class Service:
    id = "core"
    title = "Infrastructure"
    providers: tuple[str, ...] = ("mock",)

    def __init__(self, config: Config, events: Events):
        self.config, self.events = config, events
        self.state = State.UNCONFIGURED if config.enabled else State.DISABLED
        self.error = ""
        self.tools: dict[str, Provider] = {"test": self.test}
        self.lock = asyncio.Lock()
        self.calls = 0

    def health(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.id.upper(),
            "description": self.title,
            "version": "1.0",
            "status": self.state,
            "provider": self.config.provider,
            "configuration": self.config.model_dump(),
            "capabilities": list(self.tools),
            "error": self.error,
            "calls": self.calls,
            "active": self.lock.locked(),
        }

    async def initialize(self) -> None:
        self.state = State.INITIALIZING
        if self.config.provider not in self.providers:
            raise ValueError("Unsupported provider")
        from importlib.util import find_spec

        dependency = {"opencv": "cv2", "sounddevice": "sounddevice", "pyttsx3": "pyttsx3"}.get(
            self.config.provider
        )
        if dependency and find_spec(dependency) is None:
            raise ImportError(dependency)
        self.state = State.READY

    async def start(self) -> None:
        if self.state == State.DISABLED:
            raise ValueError("Enable service first")
        if self.state == State.RUNNING:
            return
        await self.initialize()
        self.state = State.RUNNING
        self.error = ""
        self.events.emit(self.id, "cognition.service.started")

    async def stop(self) -> None:
        self.state = State.STOPPED
        self.events.emit(self.id, "cognition.service.stopped")

    async def test(self, _arg: str) -> Any:
        return self.health()

    def fail(self, e: Exception) -> None:
        self.error = type(e).__name__ + " during initialization"
        self.state = State.ERROR
        self.events.emit(self.id, "cognition.service.failed", error=self.error)
