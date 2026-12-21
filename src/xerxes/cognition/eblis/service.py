from collections import deque
from typing import Any

from ..common.events import Events, correlation, uid
from ..common.schemas import Config
from ..lifecycle import Service
from ..registry import Registry
from .interfaces import Planner
from .planner import ALLOWED, plan


class Eblis(Service):
    id = "eblis"
    title = "Executive Intelligence"
    providers = ("rule_based",)

    def __init__(self, c: Config, e: Events, registry: Registry, planner: Planner = plan):
        self.plan = planner
        super().__init__(c, e)
        self.registry = registry
        self.history: deque[dict[str, Any]] = deque(maxlen=40)
        self.tools["command"] = self.test

    async def test(self, arg: str) -> Any:
        task_id = uid()
        token = correlation.set(task_id)
        self.events.emit(self.id, "eblis.task.started")
        task: dict[str, Any] = {"id": task_id, "text": arg, "status": "running", "plan": []}
        self.history.appendleft(task)
        try:
            steps = self.plan(arg or "Check all cognitive systems")
            task["plan"] = [s.model_dump() for s in steps]
            results = []
            for step in steps:
                if step.capability not in ALLOWED[step.subsystem]:
                    raise ValueError("Tool unavailable")
                results.append(await self.registry.call(step))
            task.update(
                status="completed",
                response=", ".join(s.subsystem.upper() + " " + s.capability for s in steps),
            )
            self.events.emit(self.id, "eblis.task.completed")
            return {**task, "results": results}
        except Exception:
            task["status"] = "failed"
            self.events.emit(self.id, "eblis.task.failed")
            raise
        finally:
            correlation.reset(token)
