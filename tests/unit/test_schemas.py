import pytest
from datetime import date
from pydantic import ValidationError

from app.models.schemas import (
    WebhookPayload,
    WebhookEventResponse,
    Vehicle,
    ReservationRequest,
)


class TestWebhookPayload:
    def test_valid_full_payload(self):
        payload = WebhookPayload(
            event_id="evt-001",
            plate="ABC1D23",
            vehicle_id="v-001",
            brand="Toyota",
            model="Corolla",
            year=2023,
            color="Branco",
            daily_price=150.0,
            owner_name="João",
            city="São Paulo",
        )
        assert payload.event_id == "evt-001"
        assert payload.plate == "ABC1D23"
        assert payload.vehicle_id == "v-001"
        assert payload.brand == "Toyota"

    def test_valid_minimal_payload(self):
        payload = WebhookPayload(
            event_id="evt-001",
            plate="ABC1D23",
            vehicle_id="v-001",
        )
        assert payload.event_id == "evt-001"
        assert payload.brand is None
        assert payload.model is None

    def test_missing_event_id(self):
        with pytest.raises(ValidationError):
            WebhookPayload(plate="ABC1D23", vehicle_id="v-001")

    def test_missing_plate(self):
        with pytest.raises(ValidationError):
            WebhookPayload(event_id="evt-001", vehicle_id="v-001")

    def test_missing_vehicle_id(self):
        with pytest.raises(ValidationError):
            WebhookPayload(event_id="evt-001", plate="ABC1D23")

    def test_model_dump(self):
        payload = WebhookPayload(event_id="evt-001", plate="ABC", vehicle_id="v-001")
        data = payload.model_dump()
        assert data["event_id"] == "evt-001"
        assert "plate" in data
        assert "vehicle_id" in data


class TestWebhookEventResponse:
    def test_from_attributes(self):
        from app.models.orm import WebhookEvent, EventStatus
        from datetime import datetime

        event = WebhookEvent(
            id="evt-001",
            vehicle_plate="ABC1D23",
            vehicle_id="v-001",
            status=EventStatus.pending,
            created_at=datetime(2024, 1, 1),
        )
        response = WebhookEventResponse.model_validate(event)
        assert response.id == "evt-001"
        assert response.status == "pending"


class TestVehicle:
    def test_valid_vehicle(self):
        v = Vehicle(
            id="v-001",
            plate="ABC1D23",
            brand="Toyota",
            model="Corolla",
            year=2023,
            color="Branco",
            daily_price=150.0,
            is_available=True,
            owner_name="João",
            city="São Paulo",
        )
        assert v.is_available is True

    def test_defaults(self):
        v = Vehicle(id="v-001", plate="ABC1D23")
        assert v.brand is None
        assert v.is_available is True


class TestReservationRequest:
    def test_valid_request(self):
        req = ReservationRequest(
            vehicle_id="v-001",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 5),
        )
        assert req.vehicle_id == "v-001"
        assert req.start_date < req.end_date

    def test_missing_vehicle_id(self):
        with pytest.raises(ValidationError):
            ReservationRequest(start_date=date(2024, 1, 1), end_date=date(2024, 1, 5))
