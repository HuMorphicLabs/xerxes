from pydantic import Field

from ..common.schemas import Config


class Settings(Config):
    provider: str = "mock"
    database: str = "postgresql"
    audit_days: int = Field(90, ge=1)
    recognition: bool = False
    detector: str = ""
    model: str = ""
    version: str = "local"
