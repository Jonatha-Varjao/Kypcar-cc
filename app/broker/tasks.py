from app.broker.broker import broker
from app.core.logging import get_logger

logger = get_logger(__name__)


@broker.task
async def process_vehicle_event(event_id: str) -> None:
    from app.clients.kypcar import KypcarClient
    from app.core.config import settings
    from app.db.session import AsyncSessionFactory
    from app.services.auth_service import AuthService
    from app.services.event_service import EventService

    logger.info("task.received", event_id=event_id)

    client = KypcarClient(base_url=settings.kypcar_api_url)
    try:
        auth = AuthService(client)
        await auth.login()

        async with AsyncSessionFactory() as session:
            service = EventService(client, session)
            await service.process(event_id)
    finally:
        await client.aclose()
