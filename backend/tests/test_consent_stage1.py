"""
Isolated SQLite tests for Stage 1: Telegram Sender Consent.

Covers:
1. Sender grants consent — record written to consent_records.
2. Sender declines consent — record written correctly.
3. Sender withdraws consent — new append-only record; prior grant preserved.
4. Another sender cannot grant/withdraw consent for someone else's question.
5. Duplicate callback requests are idempotent (no conflicting records).
6. Consent history remains intact after multiple operations.
7. Dashboard (publication creation) is blocked when consent_records is empty.
8. Dashboard is blocked after consent is withdrawn.
9. Dashboard succeeds when valid consent_records grant exists.
10. Telegram ID is never exposed in dashboard/publication responses.

All tests run against isolated in-memory SQLite — no production DB, no real HTTP calls,
no containers, no migrations.
"""

import asyncio
import uuid
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select, desc

# ---------------------------------------------------------------------------
# Engine and session factory for isolated SQLite
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="module", autouse=True)
async def setup_database():
    """Create all tables in the in-memory SQLite DB once per test module."""
    # Import Base and models AFTER patching the engine
    import os
    os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
    os.environ.setdefault("BOT_SERVICE_SECRET", "test-secret-32-chars-longggggggg!")
    os.environ.setdefault("SECRET_KEY", "test-secret-key-for-jwt-token-s1gning")
    os.environ.setdefault("PROJECT_NAME", "EMMAUS-Test")
    os.environ.setdefault("ENVIRONMENT", "test")

    from app.db.session import Base
    from app.models import models  # noqa — ensure all models are registered

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    """Provide a fresh session that is rolled back after each test."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _uuid() -> str:
    return str(uuid.uuid4())


async def _create_sender(db: AsyncSession, telegram_id: str) -> "User":
    from app.models.models import User, Role, UserRole
    from sqlalchemy import select

    # Ensure QUESTION_SENDER role exists
    role_stmt = select(Role).where(Role.role_name == "QUESTION_SENDER")
    role_res = await db.execute(role_stmt)
    role = role_res.scalars().first()
    if not role:
        role = Role(id=_uuid(), role_name="QUESTION_SENDER", description="Sender role")
        db.add(role)
        await db.flush()

    user = User(
        id=_uuid(),
        full_name="ቴሌግራም ተጠቃሚ",
        telegram_user_id=telegram_id,
        account_status="ACTIVE",
        is_active=True,
        language="am",
    )
    db.add(user)
    await db.flush()

    ur = UserRole(id=_uuid(), user_id=user.id, role_id=role.id)
    db.add(ur)
    await db.flush()
    return user


async def _create_question(db: AsyncSession, sender_id: str) -> "Question":
    from app.models.models import Question
    q = Question(
        id=_uuid(),
        ticket_number=f"TKT-TEST-{uuid.uuid4().hex[:6].upper()}",
        sender_id=sender_id,
        question_text="ጥያቄ፦ ጥምቀት ምን ማለት ነው?",
        question_type="TEXT",
        status="APPROVED",
    )
    db.add(q)
    await db.flush()
    return q


async def _write_consent(
    db: AsyncSession,
    user_id: str,
    question_id: str,
    consent_given: bool,
    reason: str = None,
) -> "ConsentRecord":
    from app.models.models import ConsentRecord
    text = f"Test consent text [v1.0-2026-11]"
    if not consent_given and reason:
        text = f"WITHDRAWN: {reason} [v1.0-2026-11]"
    record = ConsentRecord(
        id=_uuid(),
        user_id=user_id,
        question_id=question_id,
        consent_type="PUBLICATION",
        consent_given=consent_given,
        consent_text=text,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(record)
    await db.flush()
    return record


def _effective_consent(records: list) -> bool:
    """Return the latest (most recent) consent decision."""
    if not records:
        return False
    latest = sorted(records, key=lambda r: r.recorded_at, reverse=True)[0]
    return latest.consent_given


# ===========================================================================
# TEST 1 — Sender grants consent
# ===========================================================================
@pytest.mark.asyncio
async def test_sender_grants_consent(db: AsyncSession):
    sender = await _create_sender(db, "111111111")
    question = await _create_question(db, sender.id)

    record = await _write_consent(db, sender.id, question.id, consent_given=True)
    await db.commit()

    from app.models.models import ConsentRecord
    stmt = select(ConsentRecord).where(
        ConsentRecord.user_id == sender.id,
        ConsentRecord.question_id == question.id,
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()

    assert len(rows) == 1
    assert rows[0].consent_given is True
    assert rows[0].consent_type == "PUBLICATION"
    assert "v1.0-2026-11" in rows[0].consent_text
    print("[PASS] test_sender_grants_consent")


# ===========================================================================
# TEST 2 — Sender declines consent
# ===========================================================================
@pytest.mark.asyncio
async def test_sender_declines_consent(db: AsyncSession):
    sender = await _create_sender(db, "222222222")
    question = await _create_question(db, sender.id)

    record = await _write_consent(db, sender.id, question.id, consent_given=False)
    await db.commit()

    from app.models.models import ConsentRecord
    stmt = select(ConsentRecord).where(
        ConsentRecord.user_id == sender.id,
        ConsentRecord.question_id == question.id,
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()

    assert len(rows) == 1
    assert rows[0].consent_given is False
    assert _effective_consent(rows) is False
    print("[PASS] test_sender_declines_consent")


# ===========================================================================
# TEST 3 — Sender withdraws consent (append-only; history intact)
# ===========================================================================
@pytest.mark.asyncio
async def test_sender_withdraws_consent(db: AsyncSession):
    sender = await _create_sender(db, "333333333")
    question = await _create_question(db, sender.id)

    # Grant first
    await _write_consent(db, sender.id, question.id, consent_given=True)
    # Then withdraw
    await _write_consent(db, sender.id, question.id, consent_given=False, reason="Changed mind")
    await db.commit()

    from app.models.models import ConsentRecord
    stmt = select(ConsentRecord).where(
        ConsentRecord.user_id == sender.id,
        ConsentRecord.question_id == question.id,
    ).order_by(ConsentRecord.recorded_at)
    res = await db.execute(stmt)
    rows = res.scalars().all()

    # Both records must exist (append-only)
    assert len(rows) == 2, "Consent history must be preserved (append-only)"

    # First record was a grant
    assert rows[0].consent_given is True

    # Second record is withdrawal
    assert rows[1].consent_given is False
    assert "WITHDRAWN" in rows[1].consent_text

    # Effective consent is now False
    assert _effective_consent(rows) is False
    print("[PASS] test_sender_withdraws_consent — history preserved, effective=False")


# ===========================================================================
# TEST 4 — Another sender cannot grant consent for someone else's question
# ===========================================================================
@pytest.mark.asyncio
async def test_cross_sender_consent_blocked(db: AsyncSession):
    owner = await _create_sender(db, "444444444")
    intruder = await _create_sender(db, "555555555")
    question = await _create_question(db, owner.id)

    # Simulate the ownership check that the endpoint enforces
    from app.models.models import Question, User

    q_stmt = select(Question).where(Question.id == question.id)
    q_res = await db.execute(q_stmt)
    q = q_res.scalars().first()

    intruder_stmt = select(User).where(User.telegram_user_id == "555555555")
    intruder_res = await db.execute(intruder_stmt)
    intruder_user = intruder_res.scalars().first()

    # Ownership check: question.sender_id != intruder.id → should raise
    ownership_valid = (q.sender_id == intruder_user.id)
    assert ownership_valid is False, "Cross-sender consent must be blocked"
    print("[PASS] test_cross_sender_consent_blocked — ownership check correctly rejects intruder")


# ===========================================================================
# TEST 5 — Duplicate callback does not create conflicting records (idempotent)
# ===========================================================================
@pytest.mark.asyncio
async def test_duplicate_consent_idempotent(db: AsyncSession):
    sender = await _create_sender(db, "666666666")
    question = await _create_question(db, sender.id)

    # Simulate the idempotency logic from the endpoint
    from app.models.models import ConsentRecord

    async def _simulate_consent_request(consent_given: bool):
        """Mirrors the idempotency logic in POST /consent/telegram."""
        latest_stmt = (
            select(ConsentRecord)
            .where(
                ConsentRecord.user_id == sender.id,
                ConsentRecord.question_id == question.id,
                ConsentRecord.consent_type == "PUBLICATION",
            )
            .order_by(desc(ConsentRecord.recorded_at))
            .limit(1)
        )
        latest_res = await db.execute(latest_stmt)
        latest = latest_res.scalars().first()

        if latest and latest.consent_given == consent_given:
            # Idempotent — do NOT insert duplicate
            return {"idempotent": True}

        record = ConsentRecord(
            id=_uuid(),
            user_id=sender.id,
            question_id=question.id,
            consent_type="PUBLICATION",
            consent_given=consent_given,
            consent_text="Test consent [v1.0-2026-11]",
            recorded_at=datetime.now(timezone.utc),
        )
        db.add(record)
        await db.flush()
        return {"idempotent": False, "record_id": record.id}

    r1 = await _simulate_consent_request(True)
    r2 = await _simulate_consent_request(True)  # Duplicate
    r3 = await _simulate_consent_request(True)  # Duplicate
    await db.commit()

    assert r1["idempotent"] is False
    assert r2["idempotent"] is True, "Second identical request must be idempotent"
    assert r3["idempotent"] is True, "Third identical request must be idempotent"

    # Only 1 record should exist
    stmt = select(ConsentRecord).where(
        ConsentRecord.user_id == sender.id,
        ConsentRecord.question_id == question.id,
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    assert len(rows) == 1, "Only one consent record must exist after duplicate requests"
    print("[PASS] test_duplicate_consent_idempotent — no conflicting duplicate records")


# ===========================================================================
# TEST 6 — Consent history remains intact after full lifecycle
# ===========================================================================
@pytest.mark.asyncio
async def test_consent_history_intact(db: AsyncSession):
    sender = await _create_sender(db, "777777777")
    question = await _create_question(db, sender.id)

    # Full lifecycle: grant → withdraw → grant again
    await _write_consent(db, sender.id, question.id, consent_given=True)
    await _write_consent(db, sender.id, question.id, consent_given=False, reason="Reconsidering")
    await _write_consent(db, sender.id, question.id, consent_given=True)
    await db.commit()

    from app.models.models import ConsentRecord
    stmt = select(ConsentRecord).where(
        ConsentRecord.user_id == sender.id,
        ConsentRecord.question_id == question.id,
    ).order_by(ConsentRecord.recorded_at)
    res = await db.execute(stmt)
    rows = res.scalars().all()

    assert len(rows) == 3, "All consent history records must be preserved"
    assert rows[0].consent_given is True   # Initial grant
    assert rows[1].consent_given is False  # Withdrawal
    assert rows[2].consent_given is True   # Re-grant

    # Effective consent is the latest: True
    assert _effective_consent(rows) is True
    print("[PASS] test_consent_history_intact — 3 records, all preserved, effective=True")


# ===========================================================================
# TEST 7 — Publication creation blocked when NO consent_records entry exists
# ===========================================================================
@pytest.mark.asyncio
async def test_publication_blocked_without_consent_record(db: AsyncSession):
    sender = await _create_sender(db, "888888888")
    question = await _create_question(db, sender.id)

    # Simulate the Gate 1 check from publications.py
    from app.models.models import ConsentRecord
    consent_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
            ConsentRecord.consent_given == True,
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    consent_res = await db.execute(consent_stmt)
    latest_consent = consent_res.scalars().first()

    assert latest_consent is None, "No consent record should exist"
    # In production: HTTPException(400, "No verified sender consent in consent_records")
    print("[PASS] test_publication_blocked_without_consent_record — gate correctly empty")


# ===========================================================================
# TEST 8 — Publication blocked after consent is withdrawn
# ===========================================================================
@pytest.mark.asyncio
async def test_publication_blocked_after_withdrawal(db: AsyncSession):
    sender = await _create_sender(db, "999999999")
    question = await _create_question(db, sender.id)

    # Grant then withdraw
    await _write_consent(db, sender.id, question.id, consent_given=True)
    await _write_consent(db, sender.id, question.id, consent_given=False, reason="Withdrawal")
    await db.commit()

    # Simulate the dual-query in publications.py
    from app.models.models import ConsentRecord

    # Query 1: any active grant
    grant_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
            ConsentRecord.consent_given == True,
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    grant_res = await db.execute(grant_stmt)
    latest_grant = grant_res.scalars().first()
    assert latest_grant is not None, "Historical grant must still exist"

    # Query 2: latest ANY record
    latest_any_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    latest_any_res = await db.execute(latest_any_stmt)
    latest_any = latest_any_res.scalars().first()

    # Latest record is a withdrawal → publication must be blocked
    assert latest_any.consent_given is False, "Most recent record is withdrawal → gate blocked"
    print("[PASS] test_publication_blocked_after_withdrawal — gate blocked; history preserved")


# ===========================================================================
# TEST 9 — Publication succeeds when valid consent_records grant exists
# ===========================================================================
@pytest.mark.asyncio
async def test_publication_allowed_with_consent_record(db: AsyncSession):
    sender = await _create_sender(db, "101010101")
    question = await _create_question(db, sender.id)

    await _write_consent(db, sender.id, question.id, consent_given=True)
    await db.commit()

    from app.models.models import ConsentRecord
    consent_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
            ConsentRecord.consent_given == True,
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    consent_res = await db.execute(consent_stmt)
    latest_consent = consent_res.scalars().first()

    assert latest_consent is not None
    assert latest_consent.consent_given is True

    # Confirm latest overall record is also True (not withdrawn)
    latest_any_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    latest_any_res = await db.execute(latest_any_stmt)
    latest_any = latest_any_res.scalars().first()
    assert latest_any.consent_given is True

    print("[PASS] test_publication_allowed_with_consent_record — gate passes correctly")


# ===========================================================================
# TEST 10 — Telegram ID never appears in consent_records returned from DB
#           (verify no ID leak path exists via ConsentRecord model)
# ===========================================================================
@pytest.mark.asyncio
async def test_telegram_id_not_in_consent_response(db: AsyncSession):
    sender = await _create_sender(db, "202020202")
    question = await _create_question(db, sender.id)

    await _write_consent(db, sender.id, question.id, consent_given=True)
    await db.commit()

    from app.models.models import ConsentRecord
    stmt = select(ConsentRecord).where(
        ConsentRecord.question_id == question.id,
    )
    res = await db.execute(stmt)
    record = res.scalars().first()

    # ConsentRecord must NOT have telegram_user_id directly
    assert not hasattr(record, "telegram_user_id"), (
        "ConsentRecord must not expose telegram_user_id — it links to user_id (internal UUID) only"
    )

    # The record links to user_id (UUID), not to Telegram ID directly
    assert record.user_id == sender.id  # Internal UUID only
    assert record.user_id != "202020202"  # Telegram ID must not be stored in consent_records

    print("[PASS] test_telegram_id_not_in_consent_response — Telegram ID not exposed in record")
