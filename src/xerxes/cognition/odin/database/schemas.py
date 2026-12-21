from pydantic import BaseModel, ConfigDict, Field, model_validator


class Patch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=1000)
    full_name: str | None = Field(None, min_length=1, max_length=160)
    role: str | None = None
    department: str | None = None
    organization: str | None = None
    email: str | None = Field(None, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    description: str | None = None
    consent: bool | None = None
    active: bool | None = None


class Person(Patch):
    full_name: str = Field(min_length=1, max_length=160)
    role: str = ""
    department: str = ""
    organization: str = ""
    consent: bool = False
    active: bool = False

    @model_validator(mode="after")
    def validate_consent(self) -> "Person":
        if self.active and not self.consent:
            raise ValueError("Recognition requires consent")
        return self
