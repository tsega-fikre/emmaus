"""Add delivery claims and uncertain outcome tracking to answers table.

Revision ID: e1a2b3c4d5e6
Revises: c47e1b3d8a20
Create Date: 2026-11-16 11:40:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "c47e1b3d8a20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "answers" not in inspector.get_table_names():
        raise RuntimeError("Expected answers table is missing; refusing delivery claims migration")

    columns = {column["name"]: column for column in inspector.get_columns("answers")}

    with op.batch_alter_table("answers") as batch_op:
        if "delivery_status" not in columns:
            batch_op.add_column(
                sa.Column("delivery_status", sa.String(length=32), nullable=True, server_default="PENDING")
            )
            batch_op.create_index(op.f("ix_answers_delivery_status"), ["delivery_status"], unique=False)

        if "delivery_claimed_at" not in columns:
            batch_op.add_column(
                sa.Column("delivery_claimed_at", sa.DateTime(timezone=True), nullable=True)
            )

        if "delivery_claim_token" not in columns:
            batch_op.add_column(
                sa.Column("delivery_claim_token", sa.String(length=64), nullable=True)
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "answers" not in inspector.get_table_names():
        return

    columns = {column["name"]: column for column in inspector.get_columns("answers")}
    indexes = {idx["name"] for idx in inspector.get_indexes("answers")}

    with op.batch_alter_table("answers") as batch_op:
        if "delivery_claim_token" in columns:
            batch_op.drop_column("delivery_claim_token")
        if "delivery_claimed_at" in columns:
            batch_op.drop_column("delivery_claimed_at")
        if "ix_answers_delivery_status" in indexes:
            batch_op.drop_index(op.f("ix_answers_delivery_status"))
        if "delivery_status" in columns:
            batch_op.drop_column("delivery_status")
