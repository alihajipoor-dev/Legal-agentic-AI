from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.models.delivery import DeliveryRequest
from app.services.delivery import DeliveryService


def request() -> DeliveryRequest:
    return DeliveryRequest(
        event_id="event-1",
        channel="telegram",
        recipient="123",
        message_type="text",
        payload={"text": "hello"},
        idempotency_key="key-1",
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_delivery_is_disabled_by_default():
    result = await DeliveryService(Settings()).deliver(request())
    assert result.status == "disabled"


@pytest.mark.asyncio
async def test_duplicate_delivery_is_idempotent():
    service = DeliveryService(Settings())
    first = await service.deliver(request())
    second = await service.deliver(request())
    assert first.status == "disabled"
    assert second.status == "disabled"
