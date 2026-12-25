import os
from pathlib import Path

import yaml

from gateway.provider.base import Provider
from gateway.provider.mock import MockProvider
from gateway.provider.models import Model, ModelsConfigFile, ModelType
from gateway.provider.openai import OpenaiProviderAdapter

MOCK_TEXT = "The quick brown fox jumps over the lazy dog."


class ConfigurationError(Exception):
    """The models file is valid but cannot be turned into a working provider."""


class UnknownModelError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown model: {name}")


def load_models_file(path: Path) -> ModelsConfigFile:
    """Read and validate the models file. Raises if it is malformed."""
    with path.open(encoding="utf-8") as file:
        raw = yaml.safe_load(file)

    return ModelsConfigFile.model_validate(raw)


def require(model: Model, field: str, value: str | None) -> str:
    if value is None:
        raise ConfigurationError(f"model {model.name!r} needs {field}")

    return value


def require_env(model: Model, variable: str | None) -> str:
    """Read the key the models file points at.

    Missing credentials fail at startup with the variable named, rather than as
    a 401 the first real user runs into.
    """
    name = require(model, "api_key_env", variable)
    key = os.environ.get(name)
    if not key:
        raise ConfigurationError(
            f"model {model.name!r} needs {name} set in the environment"
        )

    return key


def build_provider(model: Model) -> Provider:
    """Pick the concrete class for a config entry.

    The return type is the Protocol: nothing built here inherits from it, and
    mypy checks the shape at this boundary.
    """
    match model.type:
        case ModelType.MOCK:
            return MockProvider(MOCK_TEXT)
        case ModelType.OPENAI:
            return OpenaiProviderAdapter(
                base_url=require(model, "base_url", model.base_url),
                api_key=require_env(model, model.api_key_env),
                model=model.model,
            )
        case ModelType.ANTHROPIC:
            raise NotImplementedError(f"adapter not written yet: {model.type}")


class Registry:
    """Resolves a public model name to the provider that serves it."""

    def __init__(self, models: ModelsConfigFile) -> None:
        self.name_to_provider: dict[str, Provider] = {
            model.name: build_provider(model) for model in models.models
        }

    @classmethod
    def from_file(cls, path: Path) -> "Registry":
        return cls(load_models_file(path))

    def resolve(self, name: str) -> Provider:
        if name not in self.name_to_provider:
            raise UnknownModelError(name)

        return self.name_to_provider[name]
