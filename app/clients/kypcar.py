from collections.abc import Callable
from datetime import date

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.exceptions import (
    AuthenticationError,
    ReservationError,
    VehicleNotFoundError,
    WebhookRegistrationError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class _RetryableHTTPError(Exception):
    def __init__(self, status_code: int, response: httpx.Response):
        self.status_code = status_code
        self.response = response
        super().__init__(f"Retryable HTTP {status_code}")


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, _RetryableHTTPError):
        return True
    return False


def _should_retry_response(resp: httpx.Response) -> bool:
    return resp.status_code in _RETRYABLE_STATUS_CODES


class KypcarClient:
    def __init__(self, base_url: str):
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(base_url=self._base_url, timeout=30.0)
        self._token_provider: Callable[[], str] | None = None

    def set_token_provider(self, provider: Callable[[], str]) -> None:
        self._token_provider = provider

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._token_provider:
            headers["Authorization"] = f"Bearer {self._token_provider()}"
        return headers

    @retry(
        stop=stop_after_attempt(settings.max_retries),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception(_is_retryable),
        reraise=True,
    )
    async def _request(
        self, method: str, path: str, *, with_auth: bool = True, **kwargs
    ) -> httpx.Response:
        resp = await self._client.request(
            method, path, headers=self._headers() if with_auth else {}, **kwargs
        )
        if _should_retry_response(resp):
            logger.warning(
                "http.retryable_status",
                method=method,
                path=path,
                status=resp.status_code,
            )
            raise _RetryableHTTPError(resp.status_code, resp)
        return resp

    # ── Auth ────────────────────────────────────────────────

    async def login(self, email: str, password: str) -> dict:
        resp = await self._request(
            "POST",
            "/auth/login",
            with_auth=False,
            json={"email": email, "password": password},
        )
        if resp.status_code != 200:
            raise AuthenticationError(resp.status_code, resp.text)
        return resp.json()

    async def refresh_token(self, refresh_token: str) -> dict:
        resp = await self._request(
            "POST",
            "/auth/refresh",
            with_auth=False,
            json={"refresh_token": refresh_token},
        )
        if resp.status_code != 200:
            raise AuthenticationError(resp.status_code, resp.text)
        return resp.json()

    # ── Webhooks ────────────────────────────────────────────

    async def list_webhooks(self) -> list[dict]:
        resp = await self._request("GET", "/webhooks/")
        if resp.status_code != 200:
            raise WebhookRegistrationError(resp.status_code, resp.text)
        return resp.json().get("items", [])

    async def create_webhook(self, url: str) -> dict:
        resp = await self._request("POST", "/webhooks/", json={"url": url})
        if resp.status_code not in (200, 201):
            raise WebhookRegistrationError(resp.status_code, resp.text)
        return resp.json()

    async def delete_webhook(self, webhook_id: str) -> None:
        resp = await self._request("DELETE", f"/webhooks/{webhook_id}")
        if resp.status_code not in (200, 204):
            raise WebhookRegistrationError(resp.status_code, resp.text)

    # ── Vehicles ────────────────────────────────────────────

    async def get_vehicles(self, plate: str) -> list[dict]:
        resp = await self._request("GET", "/vehicles/", params={"plate": plate})
        if resp.status_code != 200:
            raise VehicleNotFoundError(resp.status_code, resp.text)
        return resp.json()

    async def get_vehicle(self, vehicle_id: str) -> dict:
        resp = await self._request("GET", f"/vehicles/{vehicle_id}")
        if resp.status_code != 200:
            raise VehicleNotFoundError(resp.status_code, resp.text)
        return resp.json()

    # ── Reservations ────────────────────────────────────────

    async def create_reservation(
        self, vehicle_id: str, start_date: date, end_date: date
    ) -> dict:
        resp = await self._request(
            "POST",
            "/reservations/",
            json={
                "vehicle_id": vehicle_id,
                "start_date": str(start_date),
                "end_date": str(end_date),
            },
        )
        if resp.status_code not in (200, 201):
            raise ReservationError(resp.status_code, resp.text)
        return resp.json()

    # ── Lifecycle ───────────────────────────────────────────

    async def aclose(self) -> None:
        await self._client.aclose()
