from ..common.schemas import Config


class Settings(Config):
    provider: str = "rule_based"
