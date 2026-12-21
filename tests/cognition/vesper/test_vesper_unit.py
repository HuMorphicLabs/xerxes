import asyncio

from xerxes.cognition.common.events import Events
from xerxes.cognition.common.schemas import Config
from xerxes.cognition.vesper.service import Vesper
from xerxes.runtime.event_bus import EventBus


async def scenario():
    service = Vesper(Config(provider="mock"), Events(EventBus()))
    await service.test("hello")
    await service.cancel("")
    assert service.queue.empty()
    assert service.task.done()


def test_service_without_hardware():
    asyncio.run(scenario())
