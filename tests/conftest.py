import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from unittest.mock import AsyncMock

from fastapi import FastAPI, APIRouter, Depends, Query

from app.db.session import Base
from app.clients.kypcar import KypcarClient
from app.models.orm import WebhookEvent
from app.models.schemas import WebhookEventResponse, WebhookPayload


# ── Database fixtures (SQLite in-memory) ──────────────────────


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    session_factory = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def session_factory(db_engine):
    return async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)


# ── KypcarClient fixture ──────────────────────────────────────


@pytest.fixture
def kypcar_client():
    return KypcarClient(base_url="https://api.kypcar.test")


# ── Test FastAPI app (sem lifespan, sem PostgreSQL/RabbitMQ) ──


def _make_test_app(session_factory, mock_task_kiq=None):
    """Cria um app FastAPI mínimo para testes, sem lifespan."""

    async def _get_session():
        async with session_factory() as session:
            yield session

    # Webhook inline (recebe eventos)
    webhook_router = APIRouter()

    @webhook_router.post(
        "/webhook", response_model=WebhookEventResponse, status_code=201
    )
    async def receive_webhook(
        payload: WebhookPayload,
        session: AsyncSession = Depends(_get_session),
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

        if mock_task_kiq:
            await mock_task_kiq(payload.event_id)

        return event

    # Health inline
    health_router = APIRouter()

    @health_router.get("/health")
    async def health():
        return {"status": "ok"}

    # Events inline (CRUD de eventos)
    events_router = APIRouter(prefix="/webhook-events")

    @events_router.get("/", response_model=list[WebhookEventResponse])
    async def list_events(
        status: str | None = Query(None, description="Filtrar por status"),
        session: AsyncSession = Depends(_get_session),
    ):
        from sqlalchemy import select
        from app.models.orm import WebhookEvent as WE

        stmt = select(WE).order_by(WE.created_at.desc())
        if status:
            stmt = stmt.where(WE.status == status)
        result = await session.execute(stmt)
        return result.scalars().all()

    @events_router.get("/{event_id}", response_model=WebhookEventResponse)
    async def get_event(
        event_id: str,
        session: AsyncSession = Depends(_get_session),
    ):
        from fastapi import HTTPException

        event = await session.get(WebhookEvent, event_id)
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        return event

    @events_router.delete("/{event_id}", status_code=204)
    async def delete_event(
        event_id: str,
        session: AsyncSession = Depends(_get_session),
    ):
        from fastapi import HTTPException

        event = await session.get(WebhookEvent, event_id)
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        await session.delete(event)
        await session.commit()

    test_app = FastAPI()
    test_app.include_router(health_router)
    test_app.include_router(webhook_router)
    test_app.include_router(events_router)
    return test_app


@pytest_asyncio.fixture
async def test_client(session_factory):
    mock_kiq = AsyncMock()
    test_app = _make_test_app(session_factory, mock_kiq)
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.mock_kiq = mock_kiq
        yield client


# ── Helpers ───────────────────────────────────────────────────


def make_webhook_payload(
    event_id: str = "evt-001",
    plate: str = "ABC1D23",
    vehicle_id: str = "v-001",
    **kwargs,
) -> dict:
    return {
        "event_id": event_id,
        "plate": plate,
        "vehicle_id": vehicle_id,
        "brand": kwargs.get("brand", "Toyota"),
        "model": kwargs.get("model", "Corolla"),
        "year": kwargs.get("year", 2023),
        "color": kwargs.get("color", "Branco"),
        "daily_price": kwargs.get("daily_price", 1500),
        "owner_name": kwargs.get("owner_name", "João"),
        "city": kwargs.get("city", "São Paulo"),
    }
