from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models.delivery import DeliveryRequest


def test_delivery_request_accepts_contract():
    request = DeliveryRequest(
        event_id="event-1",
        channel="telegram",
        recipient="123",
        message_type="text",
        payload={"text": "hello"},
        idempotency_key="key-1",
        created_at=datetime.now(timezone.utc),
    )
    assert request.channel == "telegram"


def test_delivery_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        DeliveryRequest(
            event_id="event-1",
            channel="telegram",
            recipient="123",
            message_type="text",
            payload={"text": "hello"},
            idempotency_key="key-1",
            created_at=datetime.now(timezone.utc),
            unexpected="value",
        )
