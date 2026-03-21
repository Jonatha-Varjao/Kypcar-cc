from app.clients.kypcar import KypcarClient
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class WebhookService:
    def __init__(self, client: KypcarClient):
        self._client = client

    async def register(self) -> str:
        url = f"https://webhook.site/{settings.webhook_site_token}"

        existing = await self._client.list_webhooks()

        for wh in existing:
            wh_id = wh.get("id", "")
            wh_url = wh.get("url", "")

            if wh_url == url:
                logger.info("webhook.reused", webhook_id=wh_id, url=url)
                return wh_id

            if wh_id:
                await self._client.delete_webhook(wh_id)
                logger.info("webhook.deleted", webhook_id=wh_id)

        result = await self._client.create_webhook(url)
        webhook_id = result.get("id", "unknown")
        logger.info("webhook.registered", webhook_id=webhook_id, url=url)
        return webhook_id
