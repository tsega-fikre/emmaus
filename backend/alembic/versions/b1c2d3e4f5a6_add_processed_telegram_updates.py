"""Add processed_telegram_updates table for crash-safe webhook deduplication.

Revision ID: b1c2d3e4f5a6
Revises: a9b1c2d3e4f5
Create Date: 2026-12-09 20:50:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, Sequence[str], None] = "a9b1c2d3e4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "processed_telegram_updates" not in inspector.get_table_names():
        op.create_table(
            "processed_telegram_updates",
            sa.Column("update_id", sa.BigInteger(), autoincrement=False, nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="PROCESSING"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("update_id"),
        )


def downgrade() -> None:
    op.drop_table("processed_telegram_updates")
