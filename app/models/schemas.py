from datetime import date, datetime

from pydantic import BaseModel


# ── Webhook Event ──────────────────────────────────────────────


class WebhookPayload(BaseModel):
    event_id: str
    plate: str
    vehicle_id: str
    brand: str | None = None
    model: str | None = None
    year: int | None = None
    color: str | None = None
    daily_price: float | None = None
    owner_name: str | None = None
    city: str | None = None


class WebhookEventResponse(BaseModel):
    id: str
    vehicle_plate: str
    vehicle_id: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Vehicle ────────────────────────────────────────────────────


class Vehicle(BaseModel):
    id: str
    plate: str
    brand: str | None = None
    model: str | None = None
    year: int | None = None
    color: str | None = None
    daily_price: float | None = None
    is_available: bool = True
    owner_name: str | None = None
    city: str | None = None


# ── Reservation ────────────────────────────────────────────────


class ReservationRequest(BaseModel):
    vehicle_id: str
    start_date: date
    end_date: date


class ReservationResponse(BaseModel):
    id: str | None = None
    vehicle_id: str
    start_date: date
    end_date: date
    status: str | None = None
