from typing import Any

import httpx

from app.config import Settings
from app.models.delivery import DeliveryRequest

from .errors import ProviderError
from .http import post_with_retries


class WhatsAppProvider:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def send(self, request: DeliveryRequest) -> str:
        if not self.settings.whatsapp_access_token or not self.settings.whatsapp_phone_number_id:
            raise ProviderError("WhatsApp credentials are not configured")
        endpoint = (
            f"{self.settings.whatsapp_api_base_url.rstrip('/')}/"
            f"{self.settings.whatsapp_api_version}/"
            f"{self.settings.whatsapp_phone_number_id}/messages"
        )
        if request.message_type == "text":
            text = request.payload.get("text")
            if not isinstance(text, str) or not text:
                raise ProviderError("text payload requires a non-empty payload.text")
            body: dict[str, Any] = {
                "messaging_product": "whatsapp",
                "to": request.recipient,
                "type": "text",
                "text": {"body": text},
            }
        elif request.message_type == "template":
            name = request.payload.get("name")
            language = request.payload.get("language", {"code": "en_US"})
            components = request.payload.get("components", [])
            if not isinstance(name, str) or not name:
                raise ProviderError("template payload requires payload.name")
            if not isinstance(language, dict) or not isinstance(components, list):
                raise ProviderError("template language and components are malformed")
            body = {
                "messaging_product": "whatsapp",
                "to": request.recipient,
                "type": "template",
                "template": {
                    "name": name,
                    "language": language,
                    "components": components,
                },
            }
        else:
            raise ProviderError("WhatsApp supports text and template messages only")

        result = await post_with_retries(
            lambda client: client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {self.settings.whatsapp_access_token}",
                    "Content-Type": "application/json",
                },
                json=body,
            ),
            timeout=self.settings.provider_timeout_seconds,
            max_retries=self.settings.provider_max_retries,
        )
        messages = result.get("messages") or []
        if not messages or "id" not in messages[0]:
            raise ProviderError("WhatsApp response did not contain a message ID")
        return str(messages[0]["id"])
