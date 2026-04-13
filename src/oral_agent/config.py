from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.local.yaml"
EXAMPLE_CONFIG_PATH = PROJECT_ROOT / "config.example.yaml"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "oral-agent.sqlite3"


class ConfigLoadError(RuntimeError):
    """Raised when the local configuration file is missing or invalid."""


class LLMSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = "dashscope"
    api_key: str
    base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    model: str = "qwen-plus"

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, value: str) -> str:
        value = value.strip()
        if value != "dashscope":
            raise ValueError("llm.provider must be 'dashscope'.")
        return value

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("llm.api_key must not be empty.")
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith(("http://", "https://")):
            raise ValueError("llm.base_url must start with http:// or https://.")
        return value.rstrip("/")

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("llm.model must not be empty.")
        return value


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: str = "127.0.0.1"
    port: int = 7860
    debug: bool = True
    db_path: str = str(DEFAULT_DB_PATH)
    upload_dir: str = str(PROJECT_ROOT / "data" / "uploads")

    @field_validator("host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("app.host must not be empty.")
        return value

    @field_validator("port")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if not (1 <= value <= 65535):
            raise ValueError("app.port must be between 1 and 65535.")
        return value

    @field_validator("db_path")
    @classmethod
    def validate_db_path(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("app.db_path must not be empty.")
        return str(Path(value).expanduser())

    @field_validator("upload_dir")
    @classmethod
    def validate_upload_dir(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("app.upload_dir must not be empty.")
        return str(Path(value).expanduser())


class VisualToolSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    api_key: str = "EMPTY"
    base_url: str = "http://127.0.0.1:18001/v1"
    model: str = "dentistry-qwen3.5-9b"
    timeout_seconds: int = 180

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith(("http://", "https://")):
            raise ValueError("visual_tool.base_url must start with http:// or https://.")
        return value.rstrip("/")

    @field_validator("model", "api_key")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("visual_tool.model and visual_tool.api_key must not be empty.")
        return value

    @field_validator("timeout_seconds")
    @classmethod
    def validate_timeout(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("visual_tool.timeout_seconds must be positive.")
        return value


class Neo4jSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uri: str = "bolt://127.0.0.1:18687"
    username: str = "neo4j"
    password: str = "oral-neo4j-password"
    database: str = "neo4j"

    @field_validator("uri")
    @classmethod
    def validate_uri(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith(("bolt://", "neo4j://")):
            raise ValueError("neo4j.uri must start with bolt:// or neo4j://.")
        return value

    @field_validator("username", "password", "database")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("neo4j.username, neo4j.password and neo4j.database must not be empty.")
        return value


class KnowledgeToolSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    chat_model: str = "qwen-plus"
    embedding_model: str = "text-embedding-v3"
    entity_vector_path: str = "/home/sjqi/GraphRAG4OralHealth/GraphRAG_System/data/node_properties_embeddings_typed.npz"
    timeout_seconds: int = 90

    @field_validator("chat_model", "embedding_model", "entity_vector_path")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("knowledge_tool.chat_model, knowledge_tool.embedding_model and knowledge_tool.entity_vector_path must not be empty.")
        return value

    @field_validator("timeout_seconds")
    @classmethod
    def validate_timeout(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("knowledge_tool.timeout_seconds must be positive.")
        return value


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    llm: LLMSettings
    app: AppSettings
    visual_tool: VisualToolSettings = VisualToolSettings()
    neo4j: Neo4jSettings = Neo4jSettings()
    knowledge_tool: KnowledgeToolSettings = KnowledgeToolSettings()


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file) or {}
    except yaml.YAMLError as exc:
        raise ConfigLoadError(f"Failed to parse YAML in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigLoadError(f"Config file {path} must contain a top-level mapping.")

    return data


def load_settings(config_path: str | Path | None = None) -> Settings:
    path = Path(config_path).expanduser().resolve() if config_path else DEFAULT_CONFIG_PATH

    if not path.exists():
        raise ConfigLoadError(
            "Missing local config file: "
            f"{path}. Copy {EXAMPLE_CONFIG_PATH} to {path.name} and fill in your API key."
        )

    payload = _read_yaml(path)

    try:
        return Settings.model_validate(payload)
    except ValidationError as exc:
        raise ConfigLoadError(
            f"Invalid config file {path}. Please check the required fields in {EXAMPLE_CONFIG_PATH}.\n{exc}"
        ) from exc
