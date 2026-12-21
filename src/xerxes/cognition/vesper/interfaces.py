from typing import Protocol


class Synthesizer(Protocol):
    def speak(self, text: str) -> None: ...
