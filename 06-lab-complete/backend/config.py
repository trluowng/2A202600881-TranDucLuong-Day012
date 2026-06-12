"""Environment-based configuration for An production deployment."""
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from env_loader import load_lab_env


load_lab_env(Path(__file__).resolve().parent.parent)


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "An Symptom Triage"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "2.0.0"))
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())

    agent_api_key: str = field(default_factory=lambda: os.getenv("AGENT_API_KEY", ""))
    allowed_origins: list[str] = field(
        default_factory=lambda: _split_csv(os.getenv("ALLOWED_ORIGINS", "*"))
    )

    redis_url: str = field(
        default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0")
    )
    redis_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("REDIS_TIMEOUT_SECONDS", "2"))
    )

    triage_provider: str = field(default_factory=lambda: os.getenv("TRIAGE_PROVIDER", "gemini"))
    triage_model: str | None = field(default_factory=lambda: os.getenv("TRIAGE_MODEL") or None)
    history_window: int = field(
        default_factory=lambda: int(os.getenv("TRIAGE_HISTORY_WINDOW", "5"))
    )
    max_tool_rounds: int = field(
        default_factory=lambda: int(os.getenv("TRIAGE_MAX_TOOL_ROUNDS", "4"))
    )
    session_ttl_seconds: int = field(
        default_factory=lambda: int(os.getenv("SESSION_TTL_SECONDS", "2592000"))
    )

    rate_limit_per_minute: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
    )
    monthly_budget_usd: float = field(
        default_factory=lambda: float(os.getenv("MONTHLY_BUDGET_USD", "10.0"))
    )
    estimated_input_cost_per_1k: float = field(
        default_factory=lambda: float(os.getenv("INPUT_COST_PER_1K_TOKENS", "0.00010"))
    )
    estimated_output_cost_per_1k: float = field(
        default_factory=lambda: float(os.getenv("OUTPUT_COST_PER_1K_TOKENS", "0.00040"))
    )

    static_dir: str = field(
        default_factory=lambda: os.getenv(
            "STATIC_DIR",
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")),
        )
    )

    @property
    def provider_api_key_name(self) -> str:
        return {
            "gemini": "GEMINI_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
        }.get(self.triage_provider, "")

    @property
    def provider_configured(self) -> bool:
        key_name = self.provider_api_key_name
        return bool(key_name and os.getenv(key_name))

    def validate(self) -> "Settings":
        if self.environment == "production" and not self.agent_api_key:
            raise ValueError("AGENT_API_KEY must be set in production")
        if self.rate_limit_per_minute < 1:
            raise ValueError("RATE_LIMIT_PER_MINUTE must be at least 1")
        if self.monthly_budget_usd <= 0:
            raise ValueError("MONTHLY_BUDGET_USD must be greater than 0")
        if not self.provider_configured:
            logging.getLogger(__name__).warning(
                "%s is not set; the web UI will use its local rule-based fallback",
                self.provider_api_key_name or "Provider API key",
            )
        return self


settings = Settings().validate()
