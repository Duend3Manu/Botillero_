"""Configuración centralizada de BoTillero 2.0."""

from pathlib import Path
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Carga variables desde .env en la raíz del proyecto sin exponer secretos."""

    bot_name: str = "BoTillero"
    api_version: str = "2.0.0"
    brain_host: str = "127.0.0.1"
    brain_port: int = 8000
    internal_token: str = "dev-change-me"
    db_path: Path = PROJECT_ROOT / "messages.db"
    weather_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("WEATHER_API_KEY", "BOTILLERO_WEATHER_API_KEY"),
    )
    gemini_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GEMINI_API_KEY", "BOTILLERO_GEMINI_API_KEY"),
    )
    gemini_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("GEMINI_MODEL", "BOTILLERO_GEMINI_MODEL"),
    )
    groq_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GROQ_API_KEY", "BOTILLERO_GROQ_API_KEY"),
    )
    groq_model: str = Field(
        default="openai/gpt-oss-120b",
        validation_alias=AliasChoices("GROQ_MODEL", "BOTILLERO_GROQ_MODEL"),
    )
    groq_commands: bool = Field(
        default=True,
        validation_alias=AliasChoices("GROQ_COMMANDS", "BOTILLERO_GROQ_COMMANDS"),
    )
    legacy_json_sync: bool = Field(
        default=True,
        validation_alias=AliasChoices("LEGACY_JSON_SYNC", "BOTILLERO_LEGACY_JSON_SYNC"),
    )
    offivo_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("OFFIVO_ENABLED", "BOTILLERO_OFFIVO_ENABLED"),
    )
    offivo_agents_path: Path = Field(
        default=PROJECT_ROOT / "offivo_data" / "agents.json",
        validation_alias=AliasChoices("OFFIVO_AGENTS_PATH", "BOTILLERO_OFFIVO_AGENTS_PATH"),
    )
    offivo_data_path: Path = Field(
        default=PROJECT_ROOT / "offivo_data" / "data.json",
        validation_alias=AliasChoices("OFFIVO_DATA_PATH", "BOTILLERO_OFFIVO_DATA_PATH"),
    )
    bridge_url: str = Field(
        default="http://127.0.0.1:3001",
        validation_alias=AliasChoices("BOTILLERO_BRIDGE_URL"),
    )
    n8n_url: str = Field(
        default="http://127.0.0.1:5678",
        validation_alias=AliasChoices("BOTILLERO_N8N_URL"),
    )
    internal_scheduler: bool = Field(
        default=False,
        validation_alias=AliasChoices("BOTILLERO_INTERNAL_SCHEDULER"),
    )
    notification_group_id: str = Field(
        default="",
        validation_alias=AliasChoices("NOTIFICATION_GROUP_ID", "BOTILLERO_NOTIFICATION_GROUP_ID"),
    )
    virustotal_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("VIRUSTOTAL_API_KEY", "BOTILLERO_VIRUSTOTAL_API_KEY"),
    )

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_prefix="BOTILLERO_",
        extra="ignore",
    )


settings = Settings()
