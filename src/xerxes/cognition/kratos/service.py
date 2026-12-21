import asyncio
import json
from pathlib import Path
from typing import Any

from ..common.events import Events
from ..common.schemas import Config
from ..lifecycle import Service


class Kratos(Service):
    id = "kratos"
    title = "Motor Intelligence"
    providers = ("dry_run",)

    def __init__(self, c: Config, e: Events, path: Path, safety: Any):
        super().__init__(c, e)
        self.path, self.safety = path, safety
        self.skills: dict[str, Any] = {}
        self.tools.update(skills=self.catalog, preview=self.test, cancel=self.cancel)
        self.last = "idle"

    async def initialize(self) -> None:
        await super().initialize()
        self.skills = json.loads(await asyncio.to_thread(self.path.read_text, encoding="utf8"))

    async def catalog(self, _arg: str) -> Any:
        return {"skills": list(self.skills), "mock": ["wave"], "last": self.last}

    async def cancel(self, _arg: str) -> Any:
        self.last = "preview cleared"
        return {"state": self.last, "physical": False}

    async def test(self, arg: str) -> Any:
        self.events.emit(self.id, "kratos.motion.requested")
        name = {"stand": "standing"}.get(arg.lower(), arg.lower() or "standing")
        key = next((k for k in self.skills if k.lower() == name), None)
        if not key and name != "wave":
            self.events.emit(self.id, "kratos.motion.failed")
            raise ValueError("Unknown motion")
        frames = self.skills[key] if key else []
        self.last = "dry run complete"
        self.events.emit(self.id, "kratos.motion.completed", physical=False)
        return {
            "skill": key or "wave",
            "mock": not key,
            "physical": False,
            "armed": self.safety().armed,
            "frames": len(frames),
            "duration_ms": sum(f["ms"] for f in frames),
            "timeline": [f["label"] for f in frames],
        }
