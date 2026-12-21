import asyncio
from pathlib import Path

from xerxes.cognition.common.events import Events
from xerxes.cognition.common.schemas import Config
from xerxes.cognition.kratos.service import Kratos
from xerxes.runtime.event_bus import EventBus


async def scenario():
    service = Kratos(Config(provider="dry_run"), Events(EventBus()), Path("unused"), None)
    assert not (await service.cancel(""))["physical"]


def test_service_without_hardware():
    asyncio.run(scenario())
