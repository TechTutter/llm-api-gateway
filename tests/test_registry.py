from pathlib import Path

import pytest
import yaml

from gateway.provider.mock import MockProvider
from gateway.provider.models import Model, ModelsConfigFile, ModelType
from gateway.provider.registry import (
    ConfigurationError,
    Registry,
    UnknownModelError,
    load_models_file,
)

REPO_MODELS_FILE = Path("config/models.yaml")


def write_yaml(tmp_path: Path, payload: object) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def test_resolves_a_configured_name_to_a_provider() -> None:
    registry = Registry(
        ModelsConfigFile(models=[Model(name="fast", model="mock", type=ModelType.MOCK)])
    )

    assert isinstance(registry.resolve("fast"), MockProvider)


def test_unknown_name_raises_with_the_name_in_the_message() -> None:
    registry = Registry(ModelsConfigFile(models=[]))

    with pytest.raises(UnknownModelError, match="gpt-5"):
        registry.resolve("gpt-5")


def test_the_repo_models_file_loads(monkeypatch: pytest.MonkeyPatch) -> None:
    # Guards against the shipped file drifting from the models that parse it.
    # The keys it names must exist: that requirement is the point, not a chore.
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    registry = Registry.from_file(REPO_MODELS_FILE)

    assert registry.resolve("mock") is not None


def test_a_missing_api_key_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    # A 401 on someone's first real request is a worse way to learn this.
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    config = ModelsConfigFile(
        models=[
            Model(
                name="gpt",
                model="gpt-4o-mini",
                type=ModelType.OPENAI,
                base_url="https://api.openai.com/v1",
                api_key_env="OPENAI_API_KEY",
            )
        ]
    )

    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        Registry(config)


def test_a_missing_required_field_fails_the_load(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, {"models": [{"name": "x", "type": "mock"}]})

    with pytest.raises(ValueError, match="model"):
        load_models_file(path)


def test_an_unexpected_field_fails_the_load(tmp_path: Path) -> None:
    # extra="forbid": a typo in the file must stop startup, not be ignored.
    path = write_yaml(
        tmp_path,
        {"models": [{"name": "x", "model": "x", "type": "mock", "typo": 1}]},
    )

    with pytest.raises(ValueError, match="typo"):
        load_models_file(path)
