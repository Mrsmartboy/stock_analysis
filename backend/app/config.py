from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and environment variables."""

    DATABASE_URL: str = (
        "postgresql+psycopg://stockuser:stockpassword@localhost:5432/stockanalysis"
    )
    LLM_BASE_URL: str = "https://llm.codegnan.ai"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gemma4"

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    ALERT_CHECK_INTERVAL_MINUTES: int = 15
    MARKET_HOURS_ONLY: bool = True
    DEFAULT_NEAR_BEST_PCT: float = 3.0
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()

