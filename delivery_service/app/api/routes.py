from fastapi import APIRouter

from app.config import settings
from app.models.delivery import DeliveryRequest, DeliveryResponse
from app.services.delivery import DeliveryService

router = APIRouter()
service = DeliveryService(settings)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/deliver", response_model=DeliveryResponse)
async def deliver(request: DeliveryRequest) -> DeliveryResponse:
    return await service.deliver(request)
