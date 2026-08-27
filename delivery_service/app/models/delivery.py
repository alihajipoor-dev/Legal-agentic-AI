from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=256)
    channel: Literal["telegram", "whatsapp"]
    recipient: str = Field(min_length=1, max_length=256)
    message_type: Literal["text", "json_document", "template"]
    payload: dict[str, Any]
    idempotency_key: str = Field(min_length=1, max_length=256)
    created_at: datetime


class DeliveryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    channel: Literal["telegram", "whatsapp"]
    idempotency_key: str
    status: Literal["disabled", "sent", "failed", "duplicate"]
    provider_message_id: str | None = None
    error: str | None = None
