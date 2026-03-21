import pytest
from unittest.mock import AsyncMock, patch

from app.services.webhook_service import WebhookService


@pytest.fixture
def webhook_service(kypcar_client):
    return WebhookService(kypcar_client)


class TestRegister:
    async def test_creates_when_no_existing(self, webhook_service, kypcar_client):
        kypcar_client.list_webhooks = AsyncMock(return_value=[])
        kypcar_client.create_webhook = AsyncMock(return_value={"id": "wh-new"})
        kypcar_client.delete_webhook = AsyncMock()

        result = await webhook_service.register()

        assert result == "wh-new"
        kypcar_client.create_webhook.assert_called_once()
        kypcar_client.delete_webhook.assert_not_called()

    async def test_reuses_existing_with_same_url(self, webhook_service, kypcar_client):
        kypcar_client.list_webhooks = AsyncMock(
            return_value=[
                {"id": "wh-existing", "url": "https://webhook.site/test-token"}
            ]
        )
        kypcar_client.create_webhook = AsyncMock()
        kypcar_client.delete_webhook = AsyncMock()

        with patch("app.services.webhook_service.settings") as mock_settings:
            mock_settings.webhook_site_token = "test-token"
            result = await webhook_service.register()

        assert result == "wh-existing"
        kypcar_client.create_webhook.assert_not_called()
        kypcar_client.delete_webhook.assert_not_called()

    async def test_deletes_existing_with_different_url(
        self, webhook_service, kypcar_client
    ):
        kypcar_client.list_webhooks = AsyncMock(
            return_value=[{"id": "wh-old", "url": "https://webhook.site/old-token"}]
        )
        kypcar_client.delete_webhook = AsyncMock()
        kypcar_client.create_webhook = AsyncMock(return_value={"id": "wh-new"})

        with patch("app.services.webhook_service.settings") as mock_settings:
            mock_settings.webhook_site_token = "new-token"
            result = await webhook_service.register()

        assert result == "wh-new"
        kypcar_client.delete_webhook.assert_called_once_with("wh-old")
        kypcar_client.create_webhook.assert_called_once()

    async def test_deletes_multiple_and_creates_one(
        self, webhook_service, kypcar_client
    ):
        kypcar_client.list_webhooks = AsyncMock(
            return_value=[
                {"id": "wh-1", "url": "https://webhook.site/old-1"},
                {"id": "wh-2", "url": "https://webhook.site/old-2"},
            ]
        )
        kypcar_client.delete_webhook = AsyncMock()
        kypcar_client.create_webhook = AsyncMock(return_value={"id": "wh-new"})

        with patch("app.services.webhook_service.settings") as mock_settings:
            mock_settings.webhook_site_token = "my-token"
            result = await webhook_service.register()

        assert result == "wh-new"
        assert kypcar_client.delete_webhook.call_count == 2
        kypcar_client.create_webhook.assert_called_once()

    async def test_skips_webhook_without_id(self, webhook_service, kypcar_client):
        kypcar_client.list_webhooks = AsyncMock(
            return_value=[
                {"id": "", "url": "https://webhook.site/old"},
                {"id": "wh-new", "url": "https://webhook.site/my-token"},
            ]
        )
        kypcar_client.delete_webhook = AsyncMock()
        kypcar_client.create_webhook = AsyncMock()

        with patch("app.services.webhook_service.settings") as mock_settings:
            mock_settings.webhook_site_token = "my-token"
            result = await webhook_service.register()

        assert result == "wh-new"
        kypcar_client.delete_webhook.assert_not_called()
