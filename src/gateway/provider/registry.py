from pathlib import Path

import yaml

from gateway.provider.base import Provider
from gateway.provider.mock import MockProvider
from gateway.provider.models import Model, ModelsConfigFile, ModelType

MOCK_TEXT = "The quick brown fox jumps over the lazy dog."


class UnknownModelError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown model: {name}")


def load_models_file(path: Path) -> ModelsConfigFile:
    """Read and validate the models file. Raises if it is malformed."""
    with path.open(encoding="utf-8") as file:
        raw = yaml.safe_load(file)

    return ModelsConfigFile.model_validate(raw)


def build_provider(model: Model) -> Provider:
    """Pick the concrete class for a config entry.

    The return type is the Protocol: nothing built here inherits from it, and
    mypy checks the shape at this boundary.
    """
    match model.type:
        case ModelType.MOCK:
            return MockProvider(MOCK_TEXT)
        case ModelType.OPENAI | ModelType.ANTHROPIC:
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
