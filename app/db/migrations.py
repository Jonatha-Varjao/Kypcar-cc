import asyncio
import asyncpg
from alembic import command
from alembic.config import Config

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _alembic_config() -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", settings.sync_database_url)
    return cfg


async def _ensure_database_exists() -> None:
    """Cria o banco de dados caso não exista."""
    # Extrai o nome do banco e monta URL apontando para 'postgres' (db padrão)
    url = settings.database_url.replace("postgresql+asyncpg://", "")
    credentials, rest = url.split("@", 1)
    host_port, db_name = rest.rsplit("/", 1)

    # Remove query params se houver
    db_name = db_name.split("?")[0]

    system_url = f"postgresql://{credentials}@{host_port}/postgres"

    conn = await asyncpg.connect(system_url)
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", db_name
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{db_name}"')
            logger.info("db.created ", database=db_name)
        else:
            logger.info("db.exists ", database=db_name)
    finally:
        await conn.close()


def _run_migrations_sync() -> None:
    """Aplica todas as migrations pendentes (upgrade head)."""
    cfg = _alembic_config()
    command.upgrade(cfg, "head")
    logger.info("db.migrations_applied")


async def init_database() -> None:
    """Ponto único chamado no startup: garante banco + migrations atualizadas."""
    await _ensure_database_exists()
    await asyncio.to_thread(_run_migrations_sync)
