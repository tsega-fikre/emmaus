"""Add processing_token column to processed_telegram_updates for lease ownership.

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-12-09 20:58:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "d3e4f5a6b7c8"
down_revision: Union[str, Sequence[str], None] = "c2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("processed_telegram_updates")}
    if "processing_token" not in cols:
        with op.batch_alter_table("processed_telegram_updates") as batch_op:
            batch_op.add_column(sa.Column("processing_token", sa.String(length=36), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("processed_telegram_updates") as batch_op:
        batch_op.drop_column("processing_token")
