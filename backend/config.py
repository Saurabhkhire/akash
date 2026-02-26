"""Configuration for Threat Detection System."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings from environment."""

    # AkashML - Required for hackathon
    AKASHML_API_KEY: str = ""
    AKASHML_BASE_URL: str = "https://chatapi.akash.network/api/v1"
    AKASHML_MODEL: str = "llama-3-3-70b"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./threat_agent.db"

    # Notifications - optional, can run without
    RESEND_API_KEY: str = ""
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""

    # Emergency services (mock or real API)
    EMERGENCY_SERVICE_WEBHOOK: str = ""  # URL for high-risk escalation

    # Agent settings
    AGENT_POLL_INTERVAL: int = 10  # seconds
    DANGER_ZONE_THRESHOLD: int = 2  # incidents to mark area as dangerous

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
