import asyncio
from typing import Any

from ..common.events import Events
from ..common.schemas import Config
from ..lifecycle import Service


class Echo(Service):
    id = "echo"
    title = "Auditory Intelligence"
    providers = ("mock", "sounddevice")

    def __init__(self, c: Config, e: Events):
        super().__init__(c, e)
        self.tools.update(discover=self.discover, transcribe=self.test)

    async def discover(self, _arg: str) -> Any:
        if self.config.provider == "mock":
            return {"microphones": [], "simulated": True}
        import sounddevice

        return {
            "microphones": [
                d["name"]
                for d in await asyncio.to_thread(sounddevice.query_devices)
                if d["max_input_channels"]
            ]
        }

    async def test(self, arg: str) -> Any:
        self.events.emit(self.id, "echo.speech.recognized", simulated=True)
        return {"transcript": arg or "Test transcript", "simulated": True}
