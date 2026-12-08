"""Initial schema: the three check-cache tables (0008.45).

Frozen on purpose: no application models are imported. Each table is created only if it is
missing, so a cache file made by the old sqlite3 code (no alembic_version table yet) is adopted in
place and keeps its rows. On SQLite the column types are the old ones; PostgreSQL and MySQL get
keys with a length (MySQL cannot index unbounded TEXT).

Revision ID: 0001
Revises:
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KEY = sa.String(255).with_variant(sa.Text(), "sqlite")


def _create(name: str, *columns: sa.Column) -> None:  # type: ignore[type-arg]
    if sa.inspect(op.get_bind()).has_table(name):
        return
    op.create_table(name, *columns)


def upgrade() -> None:
    _create(
        "fragment_checks",
        sa.Column("username", _KEY, primary_key=True, autoincrement=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("raw_status", sa.Text),
        sa.Column("min_bid_ton", sa.Text),
        sa.Column("http_status", sa.Integer),
        sa.Column("error", sa.Text),
        sa.Column("checked_at", sa.Float, nullable=False),
    )
    _create(
        "mtproto_checks",
        sa.Column("username", _KEY, primary_key=True, autoincrement=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("available", sa.Integer),
        sa.Column("slot", sa.Integer),
        sa.Column("latency_ms", sa.Float),
        sa.Column("error", sa.Text),
        sa.Column("error_code", sa.Text),
        sa.Column("checked_at", sa.Float, nullable=False),
    )
    _create(
        "tme_checks",
        sa.Column("username", _KEY, primary_key=True, autoincrement=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("og_title", sa.Text),
        sa.Column("page_title", sa.Text),
        sa.Column("page_extra", sa.Text),
        sa.Column("http_status", sa.Integer),
        sa.Column("error", sa.Text),
        sa.Column("checked_at", sa.Float, nullable=False),
    )


def downgrade() -> None:
    # Drops the data too: a rollback to an empty schema, as for any first revision.
    for name in ("tme_checks", "mtproto_checks", "fragment_checks"):
        op.drop_table(name)
