import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")


def _flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    delivery_service_enabled: bool = _flag("DELIVERY_SERVICE_ENABLED")
    telegram_enabled: bool = _flag("TELEGRAM_ENABLED")
    whatsapp_enabled: bool = _flag("WHATSAPP_ENABLED")
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_default_chat_id: str = os.getenv("TELEGRAM_DEFAULT_CHAT_ID", "")
    telegram_api_base_url: str = os.getenv(
        "TELEGRAM_API_BASE_URL", "https://api.telegram.org"
    )
    whatsapp_access_token: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_default_recipient: str = os.getenv("WHATSAPP_DEFAULT_RECIPIENT", "")
    whatsapp_api_version: str = os.getenv("WHATSAPP_API_VERSION", "v23.0")
    whatsapp_api_base_url: str = os.getenv(
        "WHATSAPP_API_BASE_URL", "https://graph.facebook.com"
    )
    provider_timeout_seconds: float = float(
        os.getenv("DELIVERY_PROVIDER_TIMEOUT_SECONDS", "5")
    )
    provider_max_retries: int = int(os.getenv("DELIVERY_PROVIDER_MAX_RETRIES", "2"))


settings = Settings()
