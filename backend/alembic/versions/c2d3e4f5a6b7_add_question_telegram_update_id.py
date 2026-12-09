"""Add telegram_update_id unique column to questions table for idempotency.

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-12-09 20:55:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, Sequence[str], None] = "b1c2d3e4f5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("questions")}
    if "telegram_update_id" not in cols:
        with op.batch_alter_table("questions") as batch_op:
            batch_op.add_column(sa.Column("telegram_update_id", sa.BigInteger(), nullable=True))
            batch_op.create_index("ix_questions_telegram_update_id", ["telegram_update_id"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("questions") as batch_op:
        batch_op.drop_index("ix_questions_telegram_update_id")
        batch_op.drop_column("telegram_update_id")
