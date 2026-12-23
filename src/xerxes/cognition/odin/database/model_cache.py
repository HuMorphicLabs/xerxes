"""Share the CPU model across ODIN frame and photo requests."""

from functools import lru_cache

from ..providers.arcface import ArcFace


@lru_cache(maxsize=1)
def model() -> ArcFace:
    return ArcFace()


def embed(raw: bytes) -> list[float]:
    return model().embed(raw)
