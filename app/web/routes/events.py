from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.orm import EventStatus, WebhookEvent
from app.models.schemas import WebhookEventResponse

router = APIRouter(prefix="/webhook-events")


@router.get("/", response_model=list[WebhookEventResponse])
async def list_events(
    status: EventStatus | None = Query(None, description="Filtrar por status"),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(WebhookEvent).order_by(WebhookEvent.created_at.desc())
    if status:
        stmt = stmt.where(WebhookEvent.status == status.value)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/{event_id}", response_model=WebhookEventResponse)
async def get_event(
    event_id: str,
    session: AsyncSession = Depends(get_session),
):
    event = await session.get(WebhookEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: str,
    session: AsyncSession = Depends(get_session),
):
    event = await session.get(WebhookEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    await session.delete(event)
    await session.commit()
