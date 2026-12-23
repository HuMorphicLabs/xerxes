"""Frame-local face association. No camera frames or biometric vectors cached."""

from dataclasses import dataclass
from time import monotonic
from typing import Any

from .database.arc import authorized, evaluate
from .database.service import Database


def overlap(a: list[int], b: list[int]) -> float:
    x, y, w, h = a
    u, v, r, s = b
    area = max(0, min(x + w, u + r) - max(x, u)) * max(0, min(y + h, v + s) - max(y, v))
    return area / max(1, w * h + r * s - area)


@dataclass
class Track:
    box: list[int]
    pid: str | None = None
    due: float = 0
    similarity: float | None = None
    reason: str = "quality"


class Tracker:
    def __init__(self, db: Database, model: Any) -> None:
        self.db = db
        self.model = model
        self.previous: dict[int, Track] = {}
        self.serial = 0
        self.last = -1.0

    def frame(self, raw: bytes) -> list[dict[str, Any]]:
        faces = self.model.detect(raw)
        now = monotonic()
        if now - self.last > 1.5:
            self.previous.clear()
        self.last = now
        choices = [
            [
                (i, overlap(box, t.box))
                for i, t in self.previous.items()
                if overlap(box, t.box) > 0.25
            ]
            for box, _, _ in faces
        ]
        current = {}
        for (box, crop, _), options in zip(faces, choices, strict=True):
            # A crossing or split must never inherit another person's identity.
            if (
                len(options) == 1
                and sum(any(i == options[0][0] for i, _ in opts) for opts in choices) == 1
            ):
                key, score = options[0]
                t = self.previous[key]
                t.box = box
                if score < 0.5:
                    t.due = 0
            else:
                self.serial += 1
                key = self.serial
                t = Track(box)
            if now >= t.due:
                t.pid, t.similarity, t.reason = None, None, "quality"
                if crop is not None:
                    t.pid, t.similarity, t.reason = evaluate(self.db, self.model.vector(crop))
                    # A mirrored camera can differ from the original enrollment orientation.
                    # Retry only rejected, unambiguous probes with the same acceptance rules.
                    if t.reason == "weak" and hasattr(crop, "shape"):
                        flipped = evaluate(self.db, self.model.vector(crop[:, ::-1].copy()))
                        if (flipped[1] or -1) > (t.similarity or -1):
                            t.pid, t.similarity, t.reason = flipped
                    t.due = now + (5 if t.pid else 1)
            current[key] = t
        self.previous = current
        # Only a small permission lookup on cache hits, no vector search.
        allowed = authorized(self.db, [t.pid for t in current.values() if t.pid])
        result = []
        for (key, t), (_, _, confidence) in zip(current.items(), faces, strict=True):
            if t.pid and t.pid not in allowed:
                t.pid, t.similarity, t.reason, t.due = None, None, "inactive", 0
            result.append(
                {
                    "track_id": key,
                    "box": t.box,
                    "confidence": confidence,
                    "similarity": t.similarity,
                    "reason": t.reason,
                    "person_id": t.pid,
                    "name": allowed[t.pid] if t.pid else None,
                }
            )
        return result
