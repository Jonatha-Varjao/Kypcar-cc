from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.broker.tasks import process_vehicle_event
from app.db.session import get_session
from app.models.orm import WebhookEvent
from app.models.schemas import WebhookEventResponse, WebhookPayload

router = APIRouter()


@router.post("/webhook", response_model=WebhookEventResponse, status_code=201)
async def receive_webhook(
    payload: WebhookPayload,
    session: AsyncSession = Depends(get_session),
):
    event = WebhookEvent(
        id=payload.event_id,
        vehicle_plate=payload.plate,
        vehicle_id=payload.vehicle_id,
        payload=payload.model_dump(),
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)

    await process_vehicle_event.kiq(payload.event_id)

    return event
