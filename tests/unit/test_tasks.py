import importlib
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.fixture
def process_fn():
    """Carrega tasks.py com @broker.task como no-op, retorna a função real."""
    with patch("app.broker.broker.broker", MagicMock()) as mock_broker:

        def _task_decorator(fn_or_kw=None, **kw):
            if callable(fn_or_kw):
                return fn_or_kw
            return lambda fn: fn

        mock_broker.task = _task_decorator
        import app.broker.tasks

        importlib.reload(app.broker.tasks)
        return app.broker.tasks.process_vehicle_event


async def _run(process_fn, event_id: str):
    """Chama a função real com dependências mockadas."""
    mock_client = AsyncMock()
    mock_auth = AsyncMock()
    mock_session = MagicMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    mock_service = AsyncMock()

    with (
        patch("app.clients.kypcar.KypcarClient", return_value=mock_client),
        patch("app.services.auth_service.AuthService", return_value=mock_auth),
        patch("app.db.session.AsyncSessionFactory", return_value=mock_session),
        patch("app.services.event_service.EventService", return_value=mock_service),
        patch("app.core.config.settings") as mock_settings,
    ):
        mock_settings.kypcar_api_url = "https://api.test"
        await process_fn(event_id)

    return mock_client, mock_auth, mock_service


class TestProcessVehicleEvent:
    async def test_full_flow(self, process_fn):
        mock_client, mock_auth, mock_service = await _run(process_fn, "evt-task-1")

        mock_auth.login.assert_called_once()
        mock_service.process.assert_called_once_with("evt-task-1")
        mock_client.aclose.assert_called_once()

    async def test_aclose_called_even_on_error(self, process_fn):
        mock_client = AsyncMock()

        with (
            patch("app.clients.kypcar.KypcarClient", return_value=mock_client),
            patch("app.services.auth_service.AuthService") as MockAuth,
            patch("app.core.config.settings") as mock_settings,
        ):
            mock_settings.kypcar_api_url = "https://api.test"
            MockAuth.return_value.login = AsyncMock(
                side_effect=Exception("auth failed")
            )

            with pytest.raises(Exception, match="auth failed"):
                await process_fn("evt-task-err")

        mock_client.aclose.assert_called_once()

    async def test_process_error_still_closes_client(self, process_fn):
        mock_client = AsyncMock()

        with (
            patch("app.clients.kypcar.KypcarClient", return_value=mock_client),
            patch("app.services.auth_service.AuthService", return_value=AsyncMock()),
            patch("app.db.session.AsyncSessionFactory") as MockFactory,
            patch("app.services.event_service.EventService") as MockService,
            patch("app.core.config.settings") as mock_settings,
        ):
            mock_settings.kypcar_api_url = "https://api.test"
            mock_session = MagicMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            MockFactory.return_value = mock_session
            MockService.return_value.process = AsyncMock(
                side_effect=Exception("process failed")
            )

            with pytest.raises(Exception, match="process failed"):
                await process_fn("evt-task-err")

        mock_client.aclose.assert_called_once()

    async def test_passes_correct_event_id(self, process_fn):
        _, _, mock_service = await _run(process_fn, "specific-event-id-123")

        mock_service.process.assert_called_once_with("specific-event-id-123")
