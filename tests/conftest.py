"""Test setup (0008.45): database engines are closed after each test (SQLite files are released),
and a shared DATABASE_URL (db-matrix) starts every test with empty check tables."""

import os
from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def _release_database_engines() -> Iterator[None]:
    if os.environ.get("DATABASE_URL"):
        from handlechecker.shared.infrastructure import dbsync

        dbsync.drop_all(dbsync.metadata)
    yield
    from handlechecker.shared.infrastructure import dbsync

    dbsync.reset_engines()
