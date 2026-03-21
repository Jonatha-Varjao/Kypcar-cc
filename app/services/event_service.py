from datetime import date, datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.kypcar import KypcarClient
from app.core.config import settings
from app.core.logging import get_logger
from app.models.orm import EventStatus, WebhookEvent

logger = get_logger(__name__)


class EventService:
    def __init__(self, client: KypcarClient, session: AsyncSession):
        self._client = client
        self._session = session

    async def process(self, event_id: str) -> None:
        event = await self._session.get(WebhookEvent, event_id)
        if not event:
            logger.warning("event.not_found", event_id=event_id)
            return

        if event.status != EventStatus.pending:
            logger.info(
                "event.skip_idempotent",
                event_id=event_id,
                status=event.status.value,
            )
            return

        event.status = EventStatus.processing
        await self._session.commit()

        try:
            # Consultar veículo para verificar disponibilidade
            vehicle = await self._client.get_vehicle(event.vehicle_id)

            is_available = vehicle.get("is_available", False)
            if not is_available:
                event.status = EventStatus.failed
                event.processed_at = datetime.now(timezone.utc)
                await self._session.commit()
                logger.warning(
                    "event.vehicle_unavailable",
                    event_id=event_id,
                    vehicle_id=event.vehicle_id,
                )
                return

            # Criar reserva
            start = date.today()
            end = start + timedelta(days=settings.reservation_days)

            await self._client.create_reservation(event.vehicle_id, start, end)

            event.status = EventStatus.completed
            event.processed_at = datetime.now(timezone.utc)
            await self._session.commit()

            logger.info(
                "event.processed",
                event_id=event_id,
                vehicle_id=event.vehicle_id,
                plate=event.vehicle_plate,
            )

        except Exception:
            event.status = EventStatus.failed
            event.processed_at = datetime.now(timezone.utc)
            await self._session.commit()
            logger.exception("event.failed", event_id=event_id)
            raise
