import asyncio
import os
from importlib import import_module
from pathlib import Path
from typing import Any

import yaml

from .common.events import Events
from .common.schemas import Config, State
from .lifecycle import Service
from .odin.database.service import Database
from .registry import Registry


class Supervisor:
    def __init__(self, runtime: Any):
        self.runtime = runtime
        self.events = Events(runtime.event_bus)
        self.registry = Registry()
        self.db: Database | None = None
        self.problem = ""
        self.root = Path(runtime.settings.resolved_config_dir())
        self.enabled = os.getenv("XERXES_COGNITION", "1") != "0"

    async def setup(self) -> None:
        for name in ("odin", "echo", "vesper", "kratos", "eblis"):
            try:
                path = self.root / "cognition" / (name + ".yaml")
                raw = (
                    yaml.safe_load(path.read_text())
                    if path.exists()
                    else {"enabled": False, "provider": "mock"}
                )
                cls = import_module(f".{name}.config", __package__).Settings
                c = cls.model_validate(raw)
                if not self.enabled or (os.getenv("XERXES_ODIN_ONLY") == "1" and name != "odin"):
                    c.enabled = False
                args: list[Any] = []
                if name == "odin":
                    if os.getenv("XERXES_ODIN_ARCFACE") == "1" and c.enabled:
                        c.provider = "opencv"
                        c.recognition = True
                    self.db = Database(os.getenv("XERXES_ODIN_DB", c.database), c.audit_days)
                    args = [self.db]
                    if c.enabled and os.getenv("XERXES_ODIN_ENCODER") == "facenet":
                        try:
                            from .odin.providers.facenet import FaceNet

                            self.db.encoder = await asyncio.to_thread(FaceNet)
                        except Exception as exc:
                            self.problem = (
                                f"FaceNet unavailable ({type(exc).__name__}). See setup.md."
                            )
                    elif (
                        c.enabled
                        and c.recognition
                        and os.getenv("XERXES_ODIN_ENCODER") != "off"
                        and os.getenv("XERXES_ODIN_ARCFACE") != "1"
                    ):
                        try:
                            from .odin.providers.opencv import Encoder

                            self.db.encoder = await asyncio.to_thread(
                                Encoder, c.detector, c.model, c.version
                            )
                        except Exception:
                            self.problem = "Encoder unavailable"
                if name == "kratos":
                    args = [
                        self.root.parent / "apps/studio/src/pages/webots.json",
                        self.runtime.safety_snapshot,
                    ]
                if name == "eblis":
                    args = [self.registry]
                factory = getattr(import_module(f".{name}.service", __package__), name.title())
                service = factory(c, self.events, *args)
                self.registry.register(service)
                if c.enabled:
                    await self.control(name, "start")
            except Exception as exc:
                if name not in self.registry:
                    fallback = Service(Config(provider="unavailable"), self.events)
                    fallback.id = name
                    self.registry.register(fallback)
                self.registry[name].fail(exc)

    async def control(self, name: str, action: str) -> dict[str, Any]:
        s = self.registry[name]
        async with s.lock:
            if (
                (os.getenv("XERXES_ODIN_ONLY") == "1" and name != "odin")
                or not self.enabled
                or s.config.provider == "unavailable"
            ):
                raise ValueError("Check subsystem configuration")
            if action in ("stop", "disable", "restart"):
                await s.stop()
            if action == "disable":
                s.state = State.DISABLED
                s.config.enabled = False
            if action == "enable":
                s.config.enabled = True
                s.state = State.STOPPED
            if action in ("start", "enable", "restart"):
                if not s.config.enabled:
                    raise ValueError("Service disabled")
                try:
                    await s.start()
                except Exception as exc:
                    s.fail(exc)
            return s.health()

    async def close(self) -> None:
        await asyncio.gather(*(s.stop() for s in self.registry.values()), return_exceptions=True)
        if self.db:
            await asyncio.to_thread(self.db.close)
