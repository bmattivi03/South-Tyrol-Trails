import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.db.models import Base
target_metadata = Base.metadata

# Tables that live in the DB (PostGIS, Tiger geocoder, topology) but are NOT
# managed by our models.  Alembic autogenerate must ignore them.
_SYSTEM_SCHEMAS = {"tiger", "tiger_data", "topology"}
_OUR_TABLES = set(target_metadata.tables.keys())


def include_object(object, name, type_, reflected, compare_to):
    """Return False for DB objects that autogenerate should not manage."""
    if type_ == "schema" and name in _SYSTEM_SCHEMAS:
        return False
    if type_ == "table":
        # Skip any reflected table that is not in our metadata
        if reflected and name not in _OUR_TABLES:
            return False
    return True


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (SQL script output)."""
    url = os.getenv("DATABASE_URL")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode (live connection)."""
    url = os.getenv("DATABASE_URL")
    connectable = create_async_engine(url, poolclass=pool.NullPool)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
