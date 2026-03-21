from app.core.logging import setup_logging
from app.core.config import settings

setup_logging(settings.app_env)
