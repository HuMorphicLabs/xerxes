from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class State(StrEnum):
    UNCONFIGURED = "UNCONFIGURED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    DEGRADED = "DEGRADED"
    ERROR = "ERROR"
    DISABLED = "DISABLED"


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    provider: str


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=500)
    person_id: str | None = Field(default=None,max_length=100)


class Tool(BaseModel):
    subsystem: str
    capability: str
    argument: str = ""


class Recognition(BaseModel):
    person_id: str | None = None
    model: str
    version: str
    score: float
