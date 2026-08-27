import logging
from threading import Lock

from app.config import Settings
from app.models.delivery import DeliveryRequest, DeliveryResponse
from app.providers.errors import ProviderError
from app.providers.telegram import TelegramProvider
from app.providers.whatsapp import WhatsAppProvider

logger = logging.getLogger("delivery_service")


class DeliveryService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.telegram = TelegramProvider(settings)
        self.whatsapp = WhatsAppProvider(settings)
        self._lock = Lock()
        self._completed: dict[str, DeliveryResponse] = {}

    async def deliver(self, request: DeliveryRequest) -> DeliveryResponse:
        with self._lock:
            previous = self._completed.get(request.idempotency_key)
        if previous is not None:
            return previous.model_copy(update={"status": "duplicate"})

        if not self.settings.delivery_service_enabled:
            return DeliveryResponse(
                event_id=request.event_id,
                channel=request.channel,
                idempotency_key=request.idempotency_key,
                status="disabled",
            )
        if request.channel == "telegram" and not self.settings.telegram_enabled:
            return self._disabled(request)
        if request.channel == "whatsapp" and not self.settings.whatsapp_enabled:
            return self._disabled(request)

        try:
            provider_id = (
                await self.telegram.send(request)
                if request.channel == "telegram"
                else await self.whatsapp.send(request)
            )
            result = DeliveryResponse(
                event_id=request.event_id,
                channel=request.channel,
                idempotency_key=request.idempotency_key,
                status="sent",
                provider_message_id=provider_id,
            )
            with self._lock:
                self._completed[request.idempotency_key] = result
            return result
        except ProviderError as exc:
            logger.warning(
                "delivery failed event_id=%s channel=%s retryable=%s reason=%s",
                request.event_id,
                request.channel,
                exc.retryable,
                str(exc),
            )
            return DeliveryResponse(
                event_id=request.event_id,
                channel=request.channel,
                idempotency_key=request.idempotency_key,
                status="failed",
                error=str(exc),
            )

    @staticmethod
    def _disabled(request: DeliveryRequest) -> DeliveryResponse:
        return DeliveryResponse(
            event_id=request.event_id,
            channel=request.channel,
            idempotency_key=request.idempotency_key,
            status="disabled",
        )
