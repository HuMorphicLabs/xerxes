from ..common.schemas import Config


class Settings(Config):
    provider: str = "dry_run"
