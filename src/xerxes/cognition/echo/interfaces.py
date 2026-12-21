from typing import Protocol


class AudioInput(Protocol):
    def discover(self) -> list[str]: ...
    def read(self, seconds: float) -> bytes: ...


class Transcriber(Protocol):
    def transcribe(self, frames: bytes) -> str: ...
