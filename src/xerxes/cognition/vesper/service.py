import asyncio
from typing import Any

from ..common.events import Events, correlation, uid
from ..common.schemas import Config
from ..lifecycle import Service


class Vesper(Service):
    id = "vesper"
    title = "Vocal Intelligence"
    providers = ("mock", "pyttsx3")

    def __init__(self, c: Config, e: Events):
        super().__init__(c, e)
        self.queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue(16)
        self.task: asyncio.Task[None] | None = None
        self.playback = "idle"
        self.tools.update(speak=self.test, cancel=self.cancel)

    def health(self) -> dict[str, Any]:
        return {**super().health(), "queued": self.queue.qsize(), "playback": self.playback}

    def speak(self, text: str) -> None:
        import pyttsx3

        engine = pyttsx3.init()
        voice = getattr(self.config, "voice", "")
        if voice:
            engine.setProperty("voice", voice)
        engine.say(text)
        engine.runAndWait()

    async def worker(self) -> None:
        while not self.queue.empty():
            text, cid = await self.queue.get()
            token = correlation.set(cid)
            mock = self.config.provider == "mock"
            self.playback = "simulating" if mock else "speaking"
            self.events.emit(self.id, "vesper.speech.started", simulated=mock)
            try:
                if mock:
                    await asyncio.sleep(0.1)
                else:
                    await asyncio.to_thread(self.speak, text)
                self.playback = "simulated" if mock else "completed"
                self.events.emit(self.id, "vesper.speech.completed", simulated=mock)
            except Exception:
                self.playback = "failed"
                self.error = "Speech provider failed"
                self.events.emit(self.id, "vesper.speech.failed")
            finally:
                self.queue.task_done()
                correlation.reset(token)

    async def test(self, arg: str) -> Any:
        if self.queue.full():
            raise ValueError("Speech queue full")
        self.queue.put_nowait((arg or "Hello", correlation.get() or uid()))
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self.worker())
        return {"queued": True, "simulated": self.config.provider == "mock"}

    async def cancel(self, _arg: str) -> Any:
        while not self.queue.empty():
            self.queue.get_nowait()
            self.queue.task_done()
        if self.task and not self.task.done() and self.config.provider == "mock":
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.playback = "cancelled"
        return {"pending": 0, "playback": self.playback}

    async def stop(self) -> None:
        await self.cancel("")
        await super().stop()
