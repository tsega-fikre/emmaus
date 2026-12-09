"""Add expert_link_tokens table for secure Telegram account linking.

Experts with email/password accounts can be linked to their Telegram ID
by an admin generating a single-use 24-hour token. The expert sends the
token to the bot via /link_account; the backend verifies and writes the
telegram_user_id only after token validation.

Revision ID: a9b1c2d3e4f5
Revises: f7a3c9e1b2d4
Create Date: 2026-12-08 11:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a9b1c2d3e4f5"
down_revision: Union[str, Sequence[str], None] = "f7a3c9e1b2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "expert_link_tokens" in inspector.get_table_names():
        return  # Already created (idempotent)

    op.create_table(
        "expert_link_tokens",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_by_telegram_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expert_link_tokens_user_id", "expert_link_tokens", ["user_id"])
    op.create_index("ix_expert_link_tokens_token", "expert_link_tokens", ["token"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "expert_link_tokens" not in inspector.get_table_names():
        return
    op.drop_index("ix_expert_link_tokens_token", table_name="expert_link_tokens")
    op.drop_index("ix_expert_link_tokens_user_id", table_name="expert_link_tokens")
    op.drop_table("expert_link_tokens")
