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
        self.tools.update(
            people=self.people,
            discover=self.discover,
            camera_start=self.open_camera,
            camera_stop=self.close_camera,
            frame=self.frame,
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
        await asyncio.to_thread(self.camera.start, int(arg or "0"))
        return {"camera": "open"}

    async def close_camera(self, _arg: str) -> Any:
        if self.camera:
            await asyncio.to_thread(self.camera.stop)
        return {"camera": "closed"}

    async def frame(self, _arg: str) -> bytes:
        if not self.camera:
            raise ValueError("Camera unavailable")
        return bytes(await asyncio.to_thread(self.camera.frame))

    async def stop(self) -> None:
        await self.close_camera("")
        await super().stop()

    async def people(self, _arg: str) -> Any:
        data = await asyncio.to_thread(self.db.run, "list", size=100)
        return {"total": data["total"], "people": [r["full_name"] for r in data["items"]]}
