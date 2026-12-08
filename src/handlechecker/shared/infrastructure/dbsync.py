"""Synchronous facade over SQLAlchemy 2 async for the check caches (0008.45).

Each cache is a file by default (its own path). DATABASE_URL, when set, takes all of them
(db-matrix).
Statements run on one background event loop; engines are cached per URL.
"""

import asyncio
import os
import threading
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects import mysql, postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

metadata = MetaData()

_LOOP = asyncio.new_event_loop()
_THREAD = threading.Thread(target=_LOOP.run_forever, name="db-loop", daemon=True)
_THREAD.start()
_ENGINES: dict[str, AsyncEngine] = {}


def url_for(path: Path) -> str:
    """DATABASE_URL when set (db-matrix), else the SQLite file at `path`."""
    return os.environ.get("DATABASE_URL") or f"sqlite+aiosqlite:///{path}"


def _engine(url: str) -> AsyncEngine:
    engine = _ENGINES.get(url)
    if engine is None:
        engine = create_async_engine(url)
        _ENGINES[url] = engine
    return engine


def _run[R](coro: Coroutine[Any, Any, R]) -> R:
    return asyncio.run_coroutine_threadsafe(coro, _LOOP).result()


async def _dispose(engines: list[AsyncEngine]) -> None:
    for engine in engines:
        await engine.dispose()


def reset_engines() -> None:
    """Close and forget the cached engines (tests switch URLs; Windows keeps files locked)."""
    engines = list(_ENGINES.values())
    _ENGINES.clear()
    if engines:
        _run(_dispose(engines))


async def _create(url: str, table: Table) -> None:
    async with _engine(url).begin() as conn:
        if conn.dialect.name == "sqlite":
            await conn.execute(text("PRAGMA journal_mode=WAL"))
            await conn.execute(text("PRAGMA synchronous=NORMAL"))
        await conn.run_sync(lambda c: table.create(c, checkfirst=True))


def create_table(url: str, table: Table) -> None:
    """Create-if-missing; existing rows are kept."""
    _run(_create(url, table))


async def _fetch(url: str, stmt: Any) -> list[tuple[Any, ...]]:
    async with _engine(url).connect() as conn:
        return [tuple(r) for r in (await conn.execute(stmt)).all()]


def fetch(url: str, stmt: Any) -> list[tuple[Any, ...]]:
    return _run(_fetch(url, stmt))


def fetch_one(url: str, stmt: Any) -> tuple[Any, ...] | None:
    rows = fetch(url, stmt)
    return rows[0] if rows else None


async def _execute(url: str, builders: list[Callable[[str], Any]]) -> None:
    async with _engine(url).begin() as conn:
        for build in builders:
            await conn.execute(build(conn.dialect.name))


def transaction(url: str, builders: list[Callable[[str], Any]]) -> None:
    """Statements, each built from the dialect name, in one transaction."""
    _run(_execute(url, builders))


def upsert_builder(
    table: Table, row: dict[str, Any], keys: tuple[str, ...]
) -> Callable[[str], Any]:
    """A statement builder for transaction(): upserts one row."""
    return lambda dialect: upsert(dialect, table, row, keys)


def upsert(dialect: str, table: Table, values: dict[str, Any], keys: tuple[str, ...]) -> Any:
    """INSERT ... ON CONFLICT DO UPDATE of every non-key column (ON DUPLICATE KEY on MySQL)."""
    others = [c for c in values if c not in keys]
    if dialect in ("mysql", "mariadb"):
        my = mysql.insert(table).values(values)
        return my.on_duplicate_key_update({c: my.inserted[c] for c in others})
    if dialect == "sqlite":
        lite = sqlite.insert(table).values(values)
        return lite.on_conflict_do_update(
            index_elements=list(keys), set_={c: lite.excluded[c] for c in others}
        )
    if dialect == "postgresql":
        pg = postgresql.insert(table).values(values)
        return pg.on_conflict_do_update(
            index_elements=list(keys), set_={c: pg.excluded[c] for c in others}
        )
    raise RuntimeError(f"unsupported database dialect: {dialect}")


def drop_all(tables: MetaData) -> None:
    """Test helper: drops every table of `tables` in the configured database (DATABASE_URL)."""

    async def drop() -> None:
        url = os.environ.get("DATABASE_URL", "")
        if url:
            async with _engine(url).begin() as conn:
                # The migration version table goes too, or the next upgrade would be a no-op.
                names = [
                    "alembic_version_checks",
                    *(t.name for t in reversed(tables.sorted_tables)),
                ]
                for name in names:
                    await conn.execute(text(f"DROP TABLE IF EXISTS {name}"))  # fixed names

    _run(drop())
