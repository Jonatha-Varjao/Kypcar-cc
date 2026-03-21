from unittest.mock import AsyncMock, patch

from app.clients.kypcar import KypcarClient
from app.models.orm import WebhookEvent, EventStatus
from app.services.event_service import EventService


class TestIdempotency:
    async def test_same_event_id_is_skipped(self, session_factory):
        """Processar o mesmo event_id duas vezes: segunda vez é skip."""
        client = KypcarClient(base_url="https://api.test")
        client.get_vehicle = AsyncMock(
            return_value={"id": "v-001", "is_available": True}
        )
        client.create_reservation = AsyncMock(return_value={"id": "res-001"})

        async with session_factory() as session:
            event = WebhookEvent(
                id="evt-dup",
                vehicle_plate="ABC1D23",
                vehicle_id="v-001",
                status=EventStatus.pending,
            )
            session.add(event)
            await session.commit()

            service = EventService(client, session)

            with patch("app.services.event_service.settings") as mock_settings:
                mock_settings.reservation_days = 1
                await service.process("evt-dup")

            await session.refresh(event)
            assert event.status == EventStatus.completed

            # Segunda vez: skip
            client.create_reservation.reset_mock()
            await service.process("evt-dup")
            client.create_reservation.assert_not_called()

        await client.aclose()

    async def test_different_events_same_vehicle_both_process(self, session_factory):
        """Dois eventos diferentes com mesmo vehicle_id: ambos criam reserva."""
        client = KypcarClient(base_url="https://api.test")
        client.get_vehicle = AsyncMock(
            return_value={"id": "v-shared", "is_available": True}
        )
        client.create_reservation = AsyncMock(return_value={"id": "res"})

        async with session_factory() as session:
            event1 = WebhookEvent(
                id="evt-1",
                vehicle_plate="ABC1D23",
                vehicle_id="v-shared",
                status=EventStatus.pending,
            )
            event2 = WebhookEvent(
                id="evt-2",
                vehicle_plate="ABC1D23",
                vehicle_id="v-shared",
                status=EventStatus.pending,
            )
            session.add(event1)
            session.add(event2)
            await session.commit()

            service = EventService(client, session)

            with patch("app.services.event_service.settings") as mock_settings:
                mock_settings.reservation_days = 1
                await service.process("evt-1")
                await service.process("evt-2")

            await session.refresh(event1)
            await session.refresh(event2)

            assert event1.status == EventStatus.completed
            assert event2.status == EventStatus.completed
            assert client.create_reservation.call_count == 2

        await client.aclose()

    async def test_pending_to_completed_idempotency(self, session_factory):
        """Após completar, re-processar mesmo evento é skip."""
        client = KypcarClient(base_url="https://api.test")
        client.get_vehicle = AsyncMock(
            return_value={"id": "v-001", "is_available": True}
        )
        client.create_reservation = AsyncMock(return_value={"id": "res"})

        async with session_factory() as session:
            event = WebhookEvent(
                id="evt-completed",
                vehicle_plate="ABC1D23",
                vehicle_id="v-001",
                status=EventStatus.pending,
            )
            session.add(event)
            await session.commit()

            service = EventService(client, session)

            with patch("app.services.event_service.settings") as mock_settings:
                mock_settings.reservation_days = 1
                await service.process("evt-completed")

            assert event.status == EventStatus.completed

            # Re-processar: skip
            client.create_reservation.reset_mock()
            await service.process("evt-completed")
            client.create_reservation.assert_not_called()

        await client.aclose()

    async def test_webhook_endpoint_accepts_different_events(self, test_client):
        """POST /webhook com event_ids diferentes: ambos retornam 201."""
        resp1 = await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-ep-1",
                "plate": "ABC1D23",
                "vehicle_id": "v-001",
            },
        )
        assert resp1.status_code == 201

        resp2 = await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-ep-2",
                "plate": "XYZ9Z99",
                "vehicle_id": "v-002",
            },
        )
        assert resp2.status_code == 201

    async def test_different_events_different_vehicles(self, session_factory):
        """Eventos completamente diferentes: ambos processam independentemente."""
        client = KypcarClient(base_url="https://api.test")
        client.get_vehicle = AsyncMock(
            side_effect=[
                {"id": "v-1", "is_available": True},
                {"id": "v-2", "is_available": False},
            ]
        )
        client.create_reservation = AsyncMock(return_value={"id": "res"})

        async with session_factory() as session:
            event1 = WebhookEvent(
                id="evt-a",
                vehicle_plate="CAR1A11",
                vehicle_id="v-1",
                status=EventStatus.pending,
            )
            event2 = WebhookEvent(
                id="evt-b",
                vehicle_plate="CAR2B22",
                vehicle_id="v-2",
                status=EventStatus.pending,
            )
            session.add(event1)
            session.add(event2)
            await session.commit()

            service = EventService(client, session)

            with patch("app.services.event_service.settings") as mock_settings:
                mock_settings.reservation_days = 1
                await service.process("evt-a")
                await service.process("evt-b")

            await session.refresh(event1)
            await session.refresh(event2)

            assert event1.status == EventStatus.completed
            assert event2.status == EventStatus.failed

        await client.aclose()
