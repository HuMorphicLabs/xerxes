from typing import Protocol

from ..common.schemas import Tool


class Planner(Protocol):
    def __call__(self, text: str) -> list[Tool]: ...
