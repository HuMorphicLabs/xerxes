from ..common.schemas import Config


class Settings(Config):
    provider: str = "mock"
    voice: str = ""
