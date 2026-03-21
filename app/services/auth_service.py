from datetime import datetime, timedelta, timezone

from app.clients.kypcar import KypcarClient
from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger

logger = get_logger(__name__)


class AuthService:
    def __init__(self, client: KypcarClient):
        self._client = client
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._access_expires_at: datetime | None = None

    async def login(self) -> None:
        data = await self._client.login(settings.kypcar_email, settings.kypcar_password)
        self._store_tokens(data)
        self._client.set_token_provider(self.get_access_token)
        logger.info("auth.logged_in")

    def get_access_token(self) -> str:
        if not self._access_token:
            raise AuthenticationError(401, "Not authenticated")
        return self._access_token

    async def refresh(self) -> str:
        if not self._refresh_token:
            raise AuthenticationError(401, "No refresh token available")
        data = await self._client.refresh_token(self._refresh_token)
        self._store_tokens(data)
        logger.info("auth.token_refreshed")
        return self.get_access_token()

    def is_token_expired(self) -> bool:
        if not self._access_expires_at:
            return True
        # margem de 60s para evitar expirar durante uma requisição
        return datetime.now(timezone.utc) >= self._access_expires_at

    async def ensure_valid_token(self) -> str:
        if self.is_token_expired():
            return await self.refresh()
        return self.get_access_token()

    def _store_tokens(self, data: dict) -> None:
        self._access_token = data.get("access_token")
        self._refresh_token = data.get("refresh_token")
        expires_in = data.get("expires_in")
        if expires_in:
            self._access_expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=int(expires_in)
            )
        else:
            self._access_expires_at = None
