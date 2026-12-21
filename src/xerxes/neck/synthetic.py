"""Synthetic symmetric fixture only. No motor or HAL imports."""

import math

from .models import Model, Vec


class Probe(Model):
    degrees: Vec


def transform(q: Vec, inverse: bool) -> Vec:
    a, b, yaw = map(math.radians, q)
    out = (a + b, a - b, yaw) if inverse else ((a + b) / 2, (a - b) / 2, yaw)
    if not all(math.isfinite(v) for v in out):
        raise ValueError("Nonfinite fixture result")
    x, y, z = map(math.degrees, out)
    return x, y, z
