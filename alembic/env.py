"""Alembic environment: DATABASE_URL, else the fragment cache file (each cache has its own file).

The URL is read on every run, not at import: one process can run migrations for several URLs.
"""

import asyncio
import os

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from handlechecker.shared.infrastructure.dbsync import metadata

_DEFAULT = "sqlite+aiosqlite:///data/cache/fragment_checks.sqlite"
# Own version table: several projects can share one database; the default name would collide.
VERSION_TABLE = "alembic_version_checks"


def _url() -> str:
    return os.environ.get("DATABASE_URL") or _DEFAULT


def _render_batch(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=metadata,
        render_as_batch=connection.dialect.name == "sqlite",
        version_table=VERSION_TABLE,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    engine = create_async_engine(_url(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(_render_batch)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=_url(),
        target_metadata=metadata,
        literal_binds=True,
        render_as_batch=_url().startswith("sqlite"),
        version_table=VERSION_TABLE,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_async_migrations())
