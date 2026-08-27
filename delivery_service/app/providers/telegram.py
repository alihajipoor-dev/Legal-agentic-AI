from typing import Any

import httpx

from app.config import Settings
from app.models.delivery import DeliveryRequest

from .errors import ProviderError
from .http import post_with_retries


def _text(request: DeliveryRequest) -> str:
    text = request.payload.get("text")
    if not isinstance(text, str) or not text:
        raise ProviderError("text payload requires a non-empty payload.text")
    return text


class TelegramProvider:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def send(self, request: DeliveryRequest) -> str:
        if request.message_type != "text":
            raise ProviderError("Telegram currently supports only text messages")
        if not self.settings.telegram_bot_token:
            raise ProviderError("Telegram credentials are not configured")
        endpoint = (
            f"{self.settings.telegram_api_base_url.rstrip('/')}/bot"
            f"{self.settings.telegram_bot_token}/sendMessage"
        )
        body: dict[str, Any] = {"chat_id": request.recipient, "text": _text(request)}
        result = await post_with_retries(
            lambda client: client.post(endpoint, json=body),
            timeout=self.settings.provider_timeout_seconds,
            max_retries=self.settings.provider_max_retries,
        )
        if result.get("ok") is not True:
            raise ProviderError("Telegram returned an unsuccessful response")
        message_id = result.get("result", {}).get("message_id")
        if message_id is None:
            raise ProviderError("Telegram response did not contain a message ID")
        return str(message_id)
