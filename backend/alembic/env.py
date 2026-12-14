import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

import app.models  # noqa: F401  # Register all models on Base.metadata
from app.core.config import ENV_PATH, get_settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _resolve_database_url() -> str:
    """Resolve and validate the database URL from settings."""
    if os.environ.get("DATABASE_URL") == "":
        raise RuntimeError(
            "DATABASE_URL environment variable is empty. "
            "Set a valid PostgreSQL or SQLite URL before running Alembic."
        )
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or "=" not in stripped:
                continue
            key, val = stripped.split("=", 1)
            if key.strip() == "DATABASE_URL" and not val.strip():
                raise RuntimeError(
                    "DATABASE_URL is empty in backend/.env. "
                    "Set your Supabase Session pooler connection string before running Alembic."
                )

    settings = get_settings()
    url = settings.database_url
    if not url or not url.strip():
        raise RuntimeError(
            "DATABASE_URL is empty. Configure DATABASE_URL in backend/.env."
        )
    if url.startswith("postgresql") and "@" not in url:
        raise RuntimeError(
            "DATABASE_URL for PostgreSQL is incomplete. "
            "Set your full Supabase Session pooler connection string in backend/.env."
        )
    return url


database_url = _resolve_database_url()
# Escape '%' for ConfigParser interpolation (e.g., URL-encoded passwords)
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url") or database_url
    is_sqlite = url.startswith("sqlite")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=is_sqlite,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations in 'online' mode using the provided connection."""
    is_sqlite = connection.dialect.name == "sqlite"
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=is_sqlite,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
