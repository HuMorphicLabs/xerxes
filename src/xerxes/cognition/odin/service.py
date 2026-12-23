import asyncio
from typing import Any

from ..common.events import Events
from ..common.schemas import Config
from ..lifecycle import Service
from .database.service import Database


class Odin(Service):
    id = "odin"
    title = "Visual Intelligence"
    providers = ("mock", "opencv")

    def __init__(self, c: Config, e: Events, db: Database):
        super().__init__(c, e)
        self.db = db
        self.camera: Any = None
        self.tracker: Any = None
        self.tools.update(
            people=self.people,
            discover=self.discover,
            camera_start=self.open_camera,
            camera_stop=self.close_camera,
            frame=self.frame,
            camera_tracks=self.tracks,
        )

    async def initialize(self) -> None:
        await super().initialize()
        if self.config.provider == "opencv":
            from .providers.opencv import Camera

            self.camera = Camera()

    async def discover(self, _arg: str) -> Any:
        return {
            "cameras": await asyncio.to_thread(self.camera.discover) if self.camera else [],
            "simulated": not self.camera,
        }

    async def open_camera(self, arg: str) -> Any:
        if not self.camera:
            raise ValueError("Configure OpenCV first")
        self.tracker = None
        await asyncio.to_thread(self.camera.start, int(arg or "0"))
        return {"camera": "open"}

    async def close_camera(self, _arg: str) -> Any:
        if self.camera:
            await asyncio.to_thread(self.camera.stop)
        self.tracker = None
        return {"camera": "closed"}

    async def frame(self, _arg: str) -> bytes:
        if not self.camera:
            raise ValueError("Camera unavailable")
        return bytes(await asyncio.to_thread(self.camera.frame))

    async def tracks(self, _arg: str) -> Any:
        import os

        if os.getenv("XERXES_ODIN_ARCFACE") != "1" or self.db.mem:
            raise ValueError("ArcFace requires configured PostgreSQL and ODIN models")
        if self.tracker is None:
            from .database.model_cache import model
            from .tracking import Tracker

            self.tracker = Tracker(self.db, await asyncio.to_thread(model))
        raw = await self.frame("")
        return {"tracks": await asyncio.to_thread(self.tracker.frame, raw)}

    async def stop(self) -> None:
        await self.close_camera("")
        await super().stop()

    async def people(self, _arg: str) -> Any:
        data = await asyncio.to_thread(self.db.run, "list", size=100)
        return {"total": data["total"], "people": [r["full_name"] for r in data["items"]]}
