from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.broker.broker import broker
from app.clients.kypcar import KypcarClient
from app.core.config import settings
from app.core.logging import get_logger
from app.db.migrations import init_database
from app.services.auth_service import AuthService
from app.services.webhook_service import WebhookService
from app.web.routes import health, webhook, events

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("app.starting", env=settings.app_env)

    await init_database()

    if not broker.is_worker_process:
        await broker.startup()

    # Criar client e autenticar
    client = KypcarClient(base_url=settings.kypcar_api_url)
    auth = AuthService(client)
    await auth.login()

    # Registrar webhook
    webhook_svc = WebhookService(client)
    await webhook_svc.register()

    logger.info("app.ready", webhook_token=settings.webhook_site_token)

    yield

    if not broker.is_worker_process:
        await broker.shutdown()

    await client.aclose()
    logger.info("app.shutdown")


app = FastAPI(title="Kypcar Integration", lifespan=lifespan)

app.include_router(health.router, tags=["infra"])
app.include_router(webhook.router, tags=["webhook"])
app.include_router(events.router, tags=["webhook-events"])
