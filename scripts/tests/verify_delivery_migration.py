"""
Isolated verification of delivery claims Alembic migration (upgrade and downgrade).
Runs against a disposable temporary SQLite database with zero effect on production or Docker.
"""
import os
import sys
from sqlalchemy import create_engine, MetaData, Table, Column, String, text, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
import importlib.util

spec = importlib.util.spec_from_file_location(
    "migration",
    "/home/tsega/projects/expert-question-platform/backend/alembic/versions/e1a2b3c4d5e6_add_answer_delivery_claims.py"
)
mig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mig)

db_path = "/tmp/test_migration_isolated.db"
if os.path.exists(db_path):
    os.remove(db_path)

try:
    engine = create_engine(f"sqlite:///{db_path}")
    metadata = MetaData()

    answers_table = Table(
        "answers",
        metadata,
        Column("id", String(36), primary_key=True),
        Column("answer_text", String(1000)),
    )
    metadata.create_all(engine)

    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        op = Operations(ctx)
        mig.op = op

        # Test upgrade
        print("Testing upgrade()...")
        mig.upgrade()
        conn.commit()

        insp = inspect(conn)
        cols = {c["name"] for c in insp.get_columns("answers")}
        assert "delivery_status" in cols, "delivery_status missing after upgrade"
        assert "delivery_claimed_at" in cols, "delivery_claimed_at missing after upgrade"
        assert "delivery_claim_token" in cols, "delivery_claim_token missing after upgrade"
        print("Upgrade verified successfully! Columns present:", sorted(list(cols)))

        # Test downgrade
        print("Testing downgrade()...")
        mig.downgrade()
        conn.commit()

        insp2 = inspect(conn)
        cols2 = {c["name"] for c in insp2.get_columns("answers")}
        assert "delivery_status" not in cols2, "delivery_status still present after downgrade"
        assert "delivery_claimed_at" not in cols2, "delivery_claimed_at still present after downgrade"
        assert "delivery_claim_token" not in cols2, "delivery_claim_token still present after downgrade"
        print("Downgrade verified successfully! Columns remaining:", sorted(list(cols2)))

    print("ALL MIGRATION UPGRADE & DOWNGRADE CHECKS PASSED.")
finally:
    if os.path.exists(db_path):
        os.remove(db_path)
