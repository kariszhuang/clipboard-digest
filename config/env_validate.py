import os
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator
from dotenv import dotenv_values


class EnvVars(BaseModel):
    DB_PATH: str | None = None
    LOCAL_TIMEZONE: str | None = None

    REFRESH_INTERVAL: float | None = Field(default=None, gt=0)
    SUMMARY_TRIGGER_LEN: int | None = Field(default=None, ge=0)
    POLL_INTERVAL: float | None = Field(default=None, gt=0)
    MAX_SUMMARY_THREADS: int | None = Field(default=None, ge=1)
    SUMMARY_MAX_TOKENS: int | None = Field(default=None, gt=0)
    SUMMARY_TEMPERATURE: float | None = Field(default=None, ge=0.0, le=1.0)
    SIMILARITY_THRESHOLD: int | None = Field(default=None, ge=50, le=100)

    OPENAI_API_KEY: str  # Required
    OPENAI_API_BASE_URL: str | None = None
    SUMMARY_MODEL: str | None = None

    # Insights configuration
    INSIGHTS_MODEL: str | None = None
    INSIGHTS_MAX_TOKENS: int | None = Field(default=None, gt=0)
    INSIGHTS_TEMPERATURE: float | None = Field(default=None, ge=0.0, le=1.0)
    INSIGHTS_SYSTEM_PROMPT: str | None = None

    # Time analysis configuration
    HOURS_TO_ANALYZE: int | None = Field(default=None, gt=0)
    DEFAULT_G_SECONDS: int | None = Field(default=None, ge=0)
    TIME_PROXIMITY_NORMALIZATION_FACTOR: float | None = Field(default=None, gt=0)
    CONTENT_TRUNCATE_LENGTH: int | None = Field(default=None, ge=0)

    SUMMARY_PROMPT: str | None = None
    SUMMARY_FINAL_REMINDER: str | None = None
    SUMMARY_MAX_TRIES: int | None = Field(default=None, ge=1, le=10)

    # Privacy
    PRIVACY_SKIP_CONCEALED: bool | None = None
    PRIVACY_SKIP_LIKELY_PASSWORDS: bool | None = None
    PRIVACY_REDACT_SECRETS: bool | None = None
    PRIVACY_IGNORED_APPS: str | None = None

    # Daily reports
    REPORTS_DIR: str | None = None
    REPORT_TIME: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")

    @field_validator("OPENAI_API_KEY")
    def api_key_must_not_be_placeholder(cls, v: str | None) -> str:
        """Ensure OPENAI_API_KEY is set and not left as a placeholder."""
        if not v or "YOUR_API_KEY" in v:
            raise ValueError("OPENAI_API_KEY must be set properly.")
        return v

    @field_validator("OPENAI_API_BASE_URL")
    def validate_api_base_url(cls, v: str | None) -> str | None:
        """Ensure OPENAI_API_BASE_URL starts with http:// or https:// if provided."""
        if v is not None and not v.lower().startswith(("http://", "https://")):
            raise ValueError("OPENAI_API_BASE_URL must start with http:// or https://")
        return v


def validate_env(dotenv_path: str | None = None):
    """Validate .env (from the project root) merged with the process environment."""
    if dotenv_path is None:
        dotenv_path = str(Path(__file__).resolve().parents[1] / ".env")
    env = {
        **{k: os.environ[k] for k in EnvVars.model_fields if k in os.environ},
        **dotenv_values(dotenv_path),
    }
    # Empty values mean "use the default"
    env = {k: v for k, v in env.items() if v not in ("", None)}

    try:
        EnvVars.model_validate(env)
    except ValidationError as e:
        print("❌ Environment validation failed:")
        print(str(e))
        raise SystemExit(1)
