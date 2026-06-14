from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    """Opzionale. Il web server NON la usa per le chiamate degli utenti (BYOK: ogni
    utente invia la propria key via header X-Anthropic-Api-Key). Serve solo agli
    script CLI (es. scripts/demo_interview.py --real)."""

    database_url: str = Field(
        default="sqlite+aiosqlite:///./storage/data/profilai.db",
        alias="DATABASE_URL",
    )

    storage_path: Path = Field(default=Path("./storage/skills"), alias="STORAGE_PATH")

    encryption_key_base64: str | None = Field(default=None, alias="ENCRYPTION_KEY_BASE64")

    cost_alert_usd_per_interview: float = Field(default=2.0, alias="COST_ALERT_USD_PER_INTERVIEW")

    model_interview: str = Field(default="claude-sonnet-4-6", alias="MODEL_INTERVIEW")
    model_extraction: str = Field(
        default="claude-haiku-4-5-20251001", alias="MODEL_EXTRACTION"
    )
    model_synthesis: str = Field(default="claude-opus-4-7", alias="MODEL_SYNTHESIS")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    mock_llm: bool = Field(default=False, alias="MOCK_LLM")
    """Se True, il backend usa MockLLMClient (risposte canned, costo $0)
    invece dell'SDK Anthropic. Utile per testare la UI senza spendere."""


settings = Settings()  # type: ignore[call-arg]
