import asyncio

from xerxes.cognition.common.events import Events
from xerxes.cognition.common.schemas import Config
from xerxes.cognition.echo.service import Echo
from xerxes.runtime.event_bus import EventBus


async def scenario():
    service = Echo(Config(provider="mock"), Events(EventBus()))
    assert (await service.discover(""))["microphones"] == []
    assert (await service.test("hello"))["simulated"]


def test_service_without_hardware():
    asyncio.run(scenario())
