from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ModelType(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    MOCK = "mock"


class Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    model: str = Field(min_length=1)
    type: ModelType
    base_url: str | None = None
    api_key_env: str | None = None


class ModelsConfigFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    models: list[Model]
