import pytest
from unittest.mock import AsyncMock, patch

from app.core.exceptions import AuthenticationError
from app.services.auth_service import AuthService


@pytest.fixture
def auth_service(kypcar_client):
    return AuthService(kypcar_client)


class TestLogin:
    async def test_login_stores_tokens(self, auth_service, kypcar_client):
        kypcar_client.login = AsyncMock(
            return_value={
                "access_token": "access-123",
                "refresh_token": "refresh-456",
                "expires_in": 3600,
            }
        )

        await auth_service.login()

        assert auth_service.get_access_token() == "access-123"
        assert auth_service._refresh_token == "refresh-456"

    async def test_login_calls_client_with_credentials(
        self, auth_service, kypcar_client
    ):
        kypcar_client.login = AsyncMock(
            return_value={"access_token": "tok", "refresh_token": "ref"}
        )

        with patch("app.services.auth_service.settings") as mock_settings:
            mock_settings.kypcar_email = "test@test.com"
            mock_settings.kypcar_password = "secret"
            await auth_service.login()

        kypcar_client.login.assert_called_once_with("test@test.com", "secret")

    async def test_login_sets_token_provider(self, auth_service, kypcar_client):
        kypcar_client.login = AsyncMock(
            return_value={"access_token": "tok", "refresh_token": "ref"}
        )
        kypcar_client.set_token_provider = AsyncMock()

        await auth_service.login()

        kypcar_client.set_token_provider.assert_called_once_with(
            auth_service.get_access_token
        )


class TestGetAccessToken:
    async def test_raises_if_not_authenticated(self, auth_service):
        with pytest.raises(AuthenticationError, match="Not authenticated"):
            auth_service.get_access_token()

    async def test_returns_token_after_login(self, auth_service, kypcar_client):
        kypcar_client.login = AsyncMock(
            return_value={"access_token": "my-token", "refresh_token": "ref"}
        )
        await auth_service.login()

        assert auth_service.get_access_token() == "my-token"


class TestRefresh:
    async def test_refresh_updates_tokens(self, auth_service, kypcar_client):
        kypcar_client.login = AsyncMock(
            return_value={"access_token": "old", "refresh_token": "ref-123"}
        )
        kypcar_client.refresh_token = AsyncMock(
            return_value={
                "access_token": "new-access",
                "refresh_token": "new-refresh",
                "expires_in": 3600,
            }
        )

        await auth_service.login()
        result = await auth_service.refresh()

        assert result == "new-access"
        assert auth_service._refresh_token == "new-refresh"
        kypcar_client.refresh_token.assert_called_once_with("ref-123")

    async def test_refresh_raises_without_refresh_token(self, auth_service):
        with pytest.raises(AuthenticationError, match="No refresh token"):
            await auth_service.refresh()


class TestTokenExpiry:
    async def test_expired_if_not_logged_in(self, auth_service):
        assert auth_service.is_token_expired() is True

    async def test_not_expired_with_future_expiry(self, auth_service, kypcar_client):
        kypcar_client.login = AsyncMock(
            return_value={
                "access_token": "tok",
                "refresh_token": "ref",
                "expires_in": 3600,
            }
        )
        await auth_service.login()

        assert auth_service.is_token_expired() is False

    async def test_ensure_valid_token_refreshes_when_expired(
        self, auth_service, kypcar_client
    ):
        kypcar_client.login = AsyncMock(
            return_value={
                "access_token": "tok",
                "refresh_token": "ref",
                "expires_in": 1,
            }
        )
        kypcar_client.refresh_token = AsyncMock(
            return_value={
                "access_token": "refreshed",
                "refresh_token": "new-ref",
                "expires_in": 3600,
            }
        )

        await auth_service.login()
        import asyncio

        await asyncio.sleep(1.1)

        result = await auth_service.ensure_valid_token()
        assert result == "refreshed"
        kypcar_client.refresh_token.assert_called_once()

    async def test_ensure_valid_token_returns_current_when_valid(
        self, auth_service, kypcar_client
    ):
        kypcar_client.login = AsyncMock(
            return_value={
                "access_token": "tok",
                "refresh_token": "ref",
                "expires_in": 3600,
            }
        )
        await auth_service.login()

        result = await auth_service.ensure_valid_token()
        assert result == "tok"
