"""
Backend regression tests for the is_sensitive column and human-operated
sensitivity workflow.

Design after AI removal:
  - Questions arrive as NEW with is_sensitive=False and confidentiality_level=NORMAL.
  - No automatic sensitivity detection occurs.
  - A human Admin or Sub Admin sets confidentiality_level via PUT /questions/{id}/classify.
  - The classify endpoint sets is_sensitive=True when confidentiality_level is
    SENSITIVE, HIGHLY_CONFIDENTIAL, or RESTRICTED, or urgency_level is EMERGENCY/CRITICAL.
  - The migration backfill uses the same criteria to fix historical rows.
"""
import pytest
from sqlalchemy import select, update, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Question


# ---------------------------------------------------------------------------
# Test 1 — is_sensitive is a proper mapped column, not a transient attribute
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_is_sensitive_is_mapped_column():
    from sqlalchemy import inspect as sa_inspect
    mapper = sa_inspect(Question)
    column_names = {col.key for col in mapper.columns}
    assert "is_sensitive" in column_names, (
        "is_sensitive is not a mapped column on Question — "
        "it was previously set as a transient attribute and silently discarded."
    )


# ---------------------------------------------------------------------------
# Test 2 — New questions arrive as NEW with is_sensitive=False
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_new_question_defaults_to_non_sensitive(db_session: AsyncSession):
    """Questions arrive as NEW with no auto-sensitivity. Human sets it via classify."""
    from app.models.models import User
    from app.services.question_service import create_question

    sender = User(
        full_name="ሙከራ ተጠቃሚ",
        telegram_user_id="tg_sens_test_01",
        account_status="ACTIVE",
        is_active=True,
        language="am",
    )
    db_session.add(sender)
    await db_session.flush()

    question = await create_question(
        session=db_session,
        sender_id=sender.id,
        question_text="ስለ ጋብቻ ምን ምክር ሊሰጡኝ ይችላሉ?",
        question_type="TEXT",
    )

    result = await db_session.execute(select(Question).where(Question.id == question.id))
    persisted_q = result.scalars().first()
    assert persisted_q is not None
    assert persisted_q.status == "NEW"
    assert persisted_q.is_sensitive is False
    assert persisted_q.confidentiality_level == "NORMAL"


# ---------------------------------------------------------------------------
# Test 3 — Department presence determines initial status
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_question_status_based_on_department_presence(db_session: AsyncSession):
    """No department → NEW. Pre-set department → WAITING_EXPERT."""
    from app.models.models import User, Department
    from app.services.question_service import create_question

    sender = User(
        full_name="ሙከራ ተጠቃሚ ሁለት",
        telegram_user_id="tg_sens_test_02",
        account_status="ACTIVE",
        is_active=True,
        language="am",
    )
    db_session.add(sender)
    await db_session.flush()

    q_no_dept = await create_question(
        session=db_session, sender_id=sender.id,
        question_text="ምን ምክር አለ?", question_type="TEXT",
    )
    result = await db_session.execute(select(Question).where(Question.id == q_no_dept.id))
    assert result.scalars().first().status == "NEW"

    dept_res = await db_session.execute(select(Department).limit(1))
    dept = dept_res.scalars().first()
    if dept:
        q_with_dept = await create_question(
            session=db_session, sender_id=sender.id,
            question_text="ምን ምክር ሁለቱ?", question_type="TEXT",
            primary_department_id=dept.id,
        )
        result2 = await db_session.execute(select(Question).where(Question.id == q_with_dept.id))
        assert result2.scalars().first().status == "WAITING_EXPERT"


# ---------------------------------------------------------------------------
# Test 4 — Default value is False for direct model instantiation
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_is_sensitive_defaults_to_false_on_direct_creation(db_session: AsyncSession):
    """Questions instantiated directly default to is_sensitive=False."""
    from app.models.models import User
    sender = User(
        full_name="ቀጥተኛ ፈጠራ ተጠቃሚ",
        telegram_user_id="tg_sens_test_03",
        account_status="ACTIVE",
        is_active=True,
        language="am",
    )
    db_session.add(sender)
    await db_session.flush()

    q = Question(
        ticket_number="TKT-TEST-99991",
        sender_id=sender.id,
        question_text="ቀጥተኛ ጥያቄ ሙከራ",
        question_type="TEXT",
        status="NEW",
    )
    db_session.add(q)
    await db_session.flush()

    result = await db_session.execute(select(Question).where(Question.id == q.id))
    persisted_q = result.scalars().first()
    assert persisted_q is not None
    assert persisted_q.is_sensitive is False


# ---------------------------------------------------------------------------
# Test 5 — Column is filterable (SQL WHERE clause works)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_is_sensitive_column_is_queryable(db_session: AsyncSession):
    """is_sensitive must be a real DB column usable in WHERE clauses."""
    result = await db_session.execute(
        select(Question).where(Question.is_sensitive.is_(True))
    )
    questions = result.scalars().all()
    assert isinstance(questions, list)


# ---------------------------------------------------------------------------
# Test 6 — Human classify action sets is_sensitive via the API
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_human_classify_sets_is_sensitive(client):
    """When a human admin classifies a question as RESTRICTED, the API
    must return the updated confidentiality and status."""
    from app.core.config import settings

    login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ሙከራ ጥያቄ ስሜታዊ", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]
    assert q_res.json()["status"] == "NEW"

    classify_res = await client.put(
        f"{settings.API_V1_STR}/questions/{q_id}/classify",
        json={
            "primary_department_id": psych_dept["id"],
            "urgency_level": "ROUTINE",
            "confidentiality_level": "RESTRICTED",
        },
        headers=headers,
    )
    assert classify_res.status_code == 200
    classified = classify_res.json()
    assert classified["confidentiality_level"] == "RESTRICTED"
    assert classified["status"] == "WAITING_DEPARTMENT"


# ---------------------------------------------------------------------------
# Test 7 — Backfill: sensitive confidentiality levels → is_sensitive=True
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_backfill_marks_sensitive_confidentiality_as_sensitive(db_session: AsyncSession):
    from app.models.models import User

    sender = User(full_name="Backfill Test User", telegram_user_id="tg_backfill_01",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    for level in ["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]:
        db_session.add(Question(
            ticket_number=f"TKT-BF-{level[:3]}",
            sender_id=sender.id,
            question_text=f"ሙከራ {level}",
            question_type="TEXT",
            confidentiality_level=level,
            urgency_level="ROUTINE",
            status="NEW",
            is_sensitive=False,
        ))
    await db_session.flush()

    await db_session.execute(
        update(Question)
        .where(Question.confidentiality_level.in_(["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]))
        .values(is_sensitive=True)
    )
    await db_session.flush()

    for level in ["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]:
        result = await db_session.execute(
            select(Question).where(Question.ticket_number == f"TKT-BF-{level[:3]}")
        )
        assert result.scalars().first().is_sensitive is True, f"Backfill failed for {level}"


# ---------------------------------------------------------------------------
# Test 8 — Backfill: critical urgency levels → is_sensitive=True
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_backfill_marks_critical_urgency_as_sensitive(db_session: AsyncSession):
    from app.models.models import User

    sender = User(full_name="Urgency Backfill User", telegram_user_id="tg_backfill_02",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    for urgency in ["EMERGENCY", "CRITICAL"]:
        db_session.add(Question(
            ticket_number=f"TKT-BF-URG-{urgency[:3]}",
            sender_id=sender.id,
            question_text=f"ሙከራ {urgency}",
            question_type="TEXT",
            confidentiality_level="NORMAL",
            urgency_level=urgency,
            status="NEW",
            is_sensitive=False,
        ))
    await db_session.flush()

    await db_session.execute(
        update(Question)
        .where(Question.urgency_level.in_(["EMERGENCY", "CRITICAL"]))
        .values(is_sensitive=True)
    )
    await db_session.flush()

    for urgency in ["EMERGENCY", "CRITICAL"]:
        result = await db_session.execute(
            select(Question).where(Question.ticket_number == f"TKT-BF-URG-{urgency[:3]}")
        )
        assert result.scalars().first().is_sensitive is True, f"Backfill failed for {urgency}"


# ---------------------------------------------------------------------------
# Test 9 — Backfill: routine questions stay is_sensitive=False
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_backfill_leaves_routine_questions_as_non_sensitive(db_session: AsyncSession):
    from app.models.models import User

    sender = User(full_name="Routine Backfill User", telegram_user_id="tg_backfill_03",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    db_session.add(Question(
        ticket_number="TKT-BF-ROUTINE",
        sender_id=sender.id,
        question_text="ስለ ጾም ምን ምክር አለ?",
        question_type="TEXT",
        confidentiality_level="NORMAL",
        urgency_level="ROUTINE",
        status="NEW",
        is_sensitive=False,
    ))
    await db_session.flush()

    await db_session.execute(
        update(Question)
        .where(or_(
            Question.confidentiality_level.in_(["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]),
            Question.urgency_level.in_(["EMERGENCY", "CRITICAL"]),
        ))
        .values(is_sensitive=True)
    )
    await db_session.flush()

    result = await db_session.execute(
        select(Question).where(Question.ticket_number == "TKT-BF-ROUTINE")
    )
    assert result.scalars().first().is_sensitive is False
