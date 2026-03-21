import pytest
from unittest.mock import AsyncMock, patch

from app.models.orm import EventStatus, WebhookEvent
from app.services.event_service import EventService


@pytest.fixture
def event_service(kypcar_client, db_session):
    return EventService(kypcar_client, db_session)


async def _create_event(
    session,
    event_id="evt-001",
    status=EventStatus.pending,
    plate="ABC1D23",
    vehicle_id="v-001",
):
    event = WebhookEvent(
        id=event_id,
        vehicle_plate=plate,
        vehicle_id=vehicle_id,
        status=status,
    )
    session.add(event)
    await session.commit()
    return event


class TestProcessEvent:
    async def test_not_found_returns_without_error(self, event_service):
        await event_service.process("non-existent-id")

    async def test_skip_idempotent_completed(self, event_service, db_session):
        await _create_event(db_session, status=EventStatus.completed)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock()

        await event_service.process("evt-001")

        kypcar_client.get_vehicle.assert_not_called()

    async def test_skip_idempotent_processing(self, event_service, db_session):
        await _create_event(db_session, status=EventStatus.processing)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock()

        await event_service.process("evt-001")

        kypcar_client.get_vehicle.assert_not_called()

    async def test_skip_idempotent_failed(self, event_service, db_session):
        await _create_event(db_session, status=EventStatus.failed)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock()

        await event_service.process("evt-001")

        kypcar_client.get_vehicle.assert_not_called()

    async def test_vehicle_unavailable_marks_failed(self, event_service, db_session):
        await _create_event(db_session)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock(
            return_value={"id": "v-001", "is_available": False}
        )
        kypcar_client.create_reservation = AsyncMock()

        await event_service.process("evt-001")

        event = await db_session.get(WebhookEvent, "evt-001")
        assert event.status == EventStatus.failed
        assert event.processed_at is not None
        kypcar_client.create_reservation.assert_not_called()

    async def test_success_creates_reservation(self, event_service, db_session):
        await _create_event(db_session)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock(
            return_value={"id": "v-001", "is_available": True}
        )
        kypcar_client.create_reservation = AsyncMock(return_value={"id": "res-001"})

        with patch("app.services.event_service.settings") as mock_settings:
            mock_settings.reservation_days = 2
            await event_service.process("evt-001")

        event = await db_session.get(WebhookEvent, "evt-001")
        assert event.status == EventStatus.completed
        assert event.processed_at is not None

        kypcar_client.get_vehicle.assert_called_once_with("v-001")
        kypcar_client.create_reservation.assert_called_once()

    async def test_api_error_marks_failed_and_raises(self, event_service, db_session):
        await _create_event(db_session)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock(side_effect=Exception("API down"))

        with pytest.raises(Exception, match="API down"):
            await event_service.process("evt-001")

        event = await db_session.get(WebhookEvent, "evt-001")
        assert event.status == EventStatus.failed
        assert event.processed_at is not None

    async def test_reservation_error_marks_failed(self, event_service, db_session):
        await _create_event(db_session)

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock(
            return_value={"id": "v-001", "is_available": True}
        )
        kypcar_client.create_reservation = AsyncMock(
            side_effect=Exception("Reservation failed")
        )

        with pytest.raises(Exception, match="Reservation failed"):
            await event_service.process("evt-001")

        event = await db_session.get(WebhookEvent, "evt-001")
        assert event.status == EventStatus.failed


class TestDifferentEventsSameVehicle:
    async def test_both_events_process_for_same_vehicle(
        self, event_service, db_session
    ):
        await _create_event(db_session, event_id="evt-001", vehicle_id="v-shared")
        await _create_event(db_session, event_id="evt-002", vehicle_id="v-shared")

        kypcar_client = event_service._client
        kypcar_client.get_vehicle = AsyncMock(
            return_value={"id": "v-shared", "is_available": True}
        )
        kypcar_client.create_reservation = AsyncMock(return_value={"id": "res"})

        with patch("app.services.event_service.settings") as mock_settings:
            mock_settings.reservation_days = 1
            await event_service.process("evt-001")
            await event_service.process("evt-002")

        evt1 = await db_session.get(WebhookEvent, "evt-001")
        evt2 = await db_session.get(WebhookEvent, "evt-002")

        assert evt1.status == EventStatus.completed
        assert evt2.status == EventStatus.completed
        assert kypcar_client.create_reservation.call_count == 2
