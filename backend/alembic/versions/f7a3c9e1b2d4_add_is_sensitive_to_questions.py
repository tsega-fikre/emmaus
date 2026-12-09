"""Add is_sensitive boolean column to questions table.

Fixes Bug Fix 4: question_service.py sets question.is_sensitive but the
column did not exist in the model or database, causing the assignment to
be silently discarded by SQLAlchemy.

The upgrade also backfills is_sensitive=True for every existing question
whose confidentiality_level or urgency_level already marks it as sensitive,
using the same criteria that answers.py uses for review-gating:
  - confidentiality_level IN ('SENSITIVE', 'HIGHLY_CONFIDENTIAL', 'RESTRICTED')
  - urgency_level IN ('EMERGENCY', 'CRITICAL')

This preserves the existing sensitive-answer review-gating behavior for all
historical questions: a question that was already being routed through the
review queue continues to be treated as sensitive after the migration.

Revision ID: f7a3c9e1b2d4
Revises: e1a2b3c4d5e6
Create Date: 2026-12-08 10:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f7a3c9e1b2d4"
down_revision: Union[str, Sequence[str], None] = "e1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Sensitivity criteria — mirrors the check in answers.py draft_or_submit_answer()
_SENSITIVE_CONFIDENTIALITY = ("SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED")
_SENSITIVE_URGENCY = ("EMERGENCY", "CRITICAL")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "questions" not in inspector.get_table_names():
        raise RuntimeError("Expected questions table is missing; refusing is_sensitive migration")

    columns = {col["name"] for col in inspector.get_columns("questions")}

    if "is_sensitive" not in columns:
        with op.batch_alter_table("questions") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "is_sensitive",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.text("false"),
                )
            )

    # Backfill: mark existing questions sensitive if their confidentiality_level
    # or urgency_level already qualifies them as sensitive. This ensures the
    # review-gating behavior already in place for these questions is preserved.
    questions_table = sa.table(
        "questions",
        sa.column("is_sensitive", sa.Boolean()),
        sa.column("confidentiality_level", sa.String()),
        sa.column("urgency_level", sa.String()),
    )
    op.execute(
        questions_table.update()
        .where(
            sa.or_(
                questions_table.c.confidentiality_level.in_(_SENSITIVE_CONFIDENTIALITY),
                questions_table.c.urgency_level.in_(_SENSITIVE_URGENCY),
            )
        )
        .values(is_sensitive=True)
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "questions" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("questions")}
    if "is_sensitive" in columns:
        with op.batch_alter_table("questions") as batch_op:
            batch_op.drop_column("is_sensitive")
