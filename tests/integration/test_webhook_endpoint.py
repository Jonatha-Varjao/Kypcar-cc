
from app.models.orm import WebhookEvent, EventStatus


class TestWebhookEndpoint:
    async def test_returns_201(self, test_client):
        resp = await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-001",
                "plate": "ABC1D23",
                "vehicle_id": "v-001",
            },
        )

        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == "evt-001"
        assert data["vehicle_plate"] == "ABC1D23"
        assert data["vehicle_id"] == "v-001"
        assert data["status"] == "pending"

    async def test_saves_to_db(self, test_client, session_factory):
        await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-db",
                "plate": "XYZ9Z99",
                "vehicle_id": "v-db",
            },
        )

        async with session_factory() as session:
            event = await session.get(WebhookEvent, "evt-db")
            assert event is not None
            assert event.vehicle_plate == "XYZ9Z99"
            assert event.status == EventStatus.pending

    async def test_dispatches_task(self, test_client):
        await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-task",
                "plate": "ABC1D23",
                "vehicle_id": "v-001",
            },
        )

        test_client.mock_kiq.assert_called_once_with("evt-task")

    async def test_invalid_payload_returns_422(self, test_client):
        resp = await test_client.post(
            "/webhook",
            json={
                "plate": "ABC1D23",
            },
        )
        assert resp.status_code == 422

    async def test_full_payload(self, test_client):
        resp = await test_client.post(
            "/webhook",
            json={
                "event_id": "evt-full",
                "plate": "REC9L01",
                "vehicle_id": "v-full",
                "brand": "Nissan",
                "model": "Kicks",
                "year": 2023,
                "color": "Prata",
                "daily_price": 20500,
                "owner_name": "Camila Rocha",
                "city": "Recife",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == "evt-full"

    async def test_health_endpoint(self, test_client):
        resp = await test_client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
