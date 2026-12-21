from typing import Protocol


class MotionCatalog(Protocol):
    def skills(self) -> list[str]: ...
