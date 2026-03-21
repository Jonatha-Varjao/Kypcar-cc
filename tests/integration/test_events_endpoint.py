from datetime import datetime, timezone

from app.models.orm import WebhookEvent, EventStatus


async def _seed_event(session_factory, **kwargs):
    """Helper para inserir um evento diretamente no banco."""
    event = WebhookEvent(
        id=kwargs.get("id", "evt-001"),
        vehicle_plate=kwargs.get("plate", "ABC1D23"),
        vehicle_id=kwargs.get("vehicle_id", "v-001"),
        status=kwargs.get("status", EventStatus.pending),
        payload=kwargs.get("payload"),
        created_at=kwargs.get("created_at", datetime.now(timezone.utc)),
    )
    async with session_factory() as session:
        session.add(event)
        await session.commit()


class TestListEvents:
    async def test_list_empty(self, test_client):
        resp = await test_client.get("/webhook-events/")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_list_returns_events(self, test_client, session_factory):
        await _seed_event(session_factory, id="evt-1")
        await _seed_event(session_factory, id="evt-2", plate="XYZ9Z99")

        resp = await test_client.get("/webhook-events/")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        ids = {e["id"] for e in data}
        assert ids == {"evt-1", "evt-2"}

    async def test_list_filter_by_status(self, test_client, session_factory):
        await _seed_event(session_factory, id="evt-pending", status=EventStatus.pending)
        await _seed_event(
            session_factory, id="evt-completed", status=EventStatus.completed
        )
        await _seed_event(session_factory, id="evt-failed", status=EventStatus.failed)

        resp = await test_client.get("/webhook-events/?status=completed")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == "evt-completed"
        assert data[0]["status"] == "completed"

    async def test_list_filter_no_match(self, test_client, session_factory):
        await _seed_event(session_factory, id="evt-1", status=EventStatus.pending)

        resp = await test_client.get("/webhook-events/?status=failed")
        assert resp.status_code == 200
        assert resp.json() == []


class TestGetEvent:
    async def test_get_by_id(self, test_client, session_factory):
        await _seed_event(
            session_factory, id="evt-find", plate="FIND123", vehicle_id="v-find"
        )

        resp = await test_client.get("/webhook-events/evt-find")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "evt-find"
        assert data["vehicle_plate"] == "FIND123"
        assert data["vehicle_id"] == "v-find"
        assert data["status"] == "pending"

    async def test_get_not_found(self, test_client):
        resp = await test_client.get("/webhook-events/non-existent")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Event not found"


class TestDeleteEvent:
    async def test_delete_event(self, test_client, session_factory):
        await _seed_event(session_factory, id="evt-del")

        resp = await test_client.delete("/webhook-events/evt-del")
        assert resp.status_code == 204

        # Verificar que foi deletado
        resp2 = await test_client.get("/webhook-events/evt-del")
        assert resp2.status_code == 404

    async def test_delete_not_found(self, test_client):
        resp = await test_client.delete("/webhook-events/non-existent")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Event not found"
