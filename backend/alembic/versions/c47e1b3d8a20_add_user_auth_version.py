"""Add persistent user token version for session invalidation.

Revision ID: c47e1b3d8a20
Revises: 90369dfabd14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c47e1b3d8a20"
down_revision: Union[str, Sequence[str], None] = "90369dfabd14"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "users" not in inspector.get_table_names():
        raise RuntimeError("Expected users table is missing; refusing auth_version migration")

    columns = {column["name"]: column for column in inspector.get_columns("users")}
    if "auth_version" in columns:
        column = columns["auth_version"]
        if not isinstance(column["type"], sa.Integer) or column["nullable"]:
            raise RuntimeError(
                "Existing users.auth_version has an unexpected type or nullability; refusing migration"
            )
        default = column.get("default")
        normalized_default = str(default).strip().lower() if default is not None else ""
        for cast in ("::integer", "::int4"):
            if normalized_default.endswith(cast):
                normalized_default = normalized_default[: -len(cast)].strip()
        normalized_default = normalized_default.strip("() \t\n'\"")
        if normalized_default != "1":
            raise RuntimeError(
                "Existing users.auth_version has an unexpected default; refusing migration"
            )

        invalid_values = bind.execute(
            sa.text("SELECT 1 FROM users WHERE auth_version IS NULL OR auth_version < 1 LIMIT 1")
        ).first()
        if invalid_values is not None:
            raise RuntimeError(
                "Existing users.auth_version contains invalid values; refusing migration"
            )
        return

    op.add_column(
        "users",
        sa.Column("auth_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )


def downgrade() -> None:
    # Intentionally retain auth_version: dropping it could allow old tokens to
    # become valid again if an older application version is restored.
    pass
