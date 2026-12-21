from typing import Any

from .common.schemas import State, Tool
from .lifecycle import Service


class Registry(dict[str, Service]):
    def register(self, s: Service) -> None:
        if s.id in self:
            raise ValueError("Duplicate service")
        self[s.id] = s

    def statuses(self) -> list[dict[str, Any]]:
        return [s.health() for s in self.values()]

    async def call(self, t: Tool) -> Any:
        s = self[t.subsystem]
        if t.capability == "status":
            return s.health()
        async with s.lock:
            if s.state != State.RUNNING:
                raise ValueError(f"{s.id.upper()} is {s.state}")
            if t.capability not in s.tools:
                raise ValueError("Unsupported capability")
            s.calls += 1
            try:
                result = await s.tools[t.capability](t.argument)
                s.error = ""
                return result
            except Exception as exc:
                s.error = f"{t.capability} failed ({type(exc).__name__})"
                s.events.emit(s.id, "cognition.service.failed", error=s.error)
                raise
