import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import settings

# ---------------------------------------------------------------------------
# Alembic Config object – provides access to values in alembic.ini
# ---------------------------------------------------------------------------

config = context.config

# Override the sqlalchemy.url from alembic.ini with the value from .env so
# that we never store real credentials in alembic.ini.
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# ---------------------------------------------------------------------------
# Python logging configuration
# ---------------------------------------------------------------------------

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---------------------------------------------------------------------------
# Import all ORM models so that Alembic's autogenerate can detect them.
# Add any new model modules here.
# ---------------------------------------------------------------------------

import app.models  # noqa: F401, E402  (registers User and any future models)
from app.core.database import Base  # noqa: E402  (must come after config setup)

target_metadata = Base.metadata

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def include_object(object, name, type_, reflected, compare_to):  # noqa: A002
    """Filter which database objects Alembic should manage.

    Returning False excludes an object from autogenerate comparisons.
    You can use this hook to ignore views, certain tables, etc.
    """
    return True


def run_migrations_offline() -> None:
    """Run migrations in *offline* mode.

    Configures the context with just a URL – no Engine or Connection is
    created.  This is useful when you want to generate a SQL script rather
    than execute migrations directly against the database.

    See: https://alembic.sqlalchemy.org/en/latest/offline.html
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations using an existing synchronous *connection*.

    This function is called from both the sync wrapper used by asyncio.run()
    and directly in offline mode.
    """
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations inside a sync callback.

    SQLAlchemy's async engine exposes ``run_sync`` which lets us hand off
    to the regular (synchronous) Alembic migration logic without losing the
    async connection.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # never reuse connections during migrations
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in *online* mode.

    Bridges the gap between Alembic's synchronous API and our async engine
    by running the coroutine with ``asyncio.run()``.
    """
    asyncio.run(run_async_migrations())


# ---------------------------------------------------------------------------
# Entry point – chosen by Alembic based on the invocation context
# ---------------------------------------------------------------------------

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
