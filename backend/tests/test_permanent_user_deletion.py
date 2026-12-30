import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.models.models import (
    Answer,
    AnswerReview,
    Assignment,
    AuditLog,
    Department,
    ExpertAvailability,
    ExpertLinkToken,
    ExpertProfile,
    Notification,
    Question,
    Role,
    User,
    UserRole,
)
from app.services.user_deletion_service import (
    DEFAULT_TARGET_EMAILS,
    permanently_delete_deactivated_users,
)


async def _get_role(db: AsyncSession, name: str) -> Role:
    res = await db.execute(select(Role).where(Role.role_name == name))
    role = res.scalars().first()
    assert role is not None, f"Seeded role {name} not found"
    return role


async def _get_dept(db: AsyncSession) -> Department:
    res = await db.execute(select(Department))
    dept = res.scalars().first()
    assert dept is not None, "Seeded department not found"
    return dept


async def _create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    role_name: str,
    is_active: bool = False,
    account_status: str = "DEACTIVATED",
    phone_number: str = "+251911000000",
    telegram_user_id: str | None = None,
    with_expert_profile: bool = False,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        phone_number=phone_number,
        telegram_user_id=telegram_user_id,
        hashed_password=get_password_hash("OldSecretPass123!"),
        language="am",
        is_active=is_active,
        account_status=account_status,
        auth_version=1,
    )
    db.add(user)
    await db.flush()

    role = await _get_role(db, role_name)
    dept = await _get_dept(db)
    db.add(UserRole(user_id=user.id, role_id=role.id, department_id=dept.id))

    if with_expert_profile:
        exp = ExpertProfile(
            user_id=user.id,
            professional_title="ባለሙያ",
            qualifications="Sample degree",
            experience="5 years",
            verification_status="VERIFIED",
            availability_status="AVAILABLE",
        )
        db.add(exp)
        await db.flush()
        db.add(
            ExpertAvailability(
                expert_id=exp.id,
                day_of_week=1,
                start_time="09:00",
                end_time="12:00",
                is_active=True,
            )
        )

    await db.commit()
    await db.refresh(user)
    return user


@pytest.mark.asyncio
async def test_dry_run_reports_dependencies_without_modifying_db(db_session: AsyncSession):
    target = await _create_user(
        db_session,
        email="natineelexpert@gmail.com",
        full_name="Dn natinael",
        role_name="EXPERT",
        with_expert_profile=True,
    )

    results = await permanently_delete_deactivated_users(
        db_session,
        ["NATINEELEXPERT@GMAIL.COM"],  # verify case-insensitive match
        dry_run=True,
    )

    assert len(results) == 1
    assert results[0].found is True
    assert results[0].outcome == "DRY_RUN"
    assert results[0].report is not None
    assert results[0].report.planned_action == "PURGE"
    assert results[0].report.expert_availability_count == 1

    # User must still exist untouched
    still_there = (await db_session.execute(select(User).where(User.id == target.id))).scalars().first()
    assert still_there is not None
    assert still_there.email == "natineelexpert@gmail.com"


@pytest.mark.asyncio
async def test_purge_deactivated_user_without_history_and_preserve_unrelated(db_session: AsyncSession):
    purge_user = await _create_user(
        db_session,
        email="tsegazeabfikre@gmail.com",
        full_name="Tsegazeab Fikre",
        role_name="EXPERT",
        with_expert_profile=True,
    )
    unrelated_user = await _create_user(
        db_session,
        email="keepme@example.com",
        full_name="Unrelated User",
        role_name="EXPERT",
        is_active=True,
        account_status="ACTIVE",
        with_expert_profile=True,
    )
    dept = await _get_dept(db_session)
    dept.department_head_id = purge_user.id
    db_session.add(
        Notification(
            recipient_id=purge_user.id,
            notification_type="ASSIGNMENT",
            message="old notification",
            delivery_status="SENT",
        )
    )
    db_session.add(
        ExpertLinkToken(
            user_id=purge_user.id,
            token="tok_purge_test_1234567890",
            expires_at=datetime.now(timezone.utc),
        )
    )
    await db_session.commit()

    results = await permanently_delete_deactivated_users(
        db_session,
        [purge_user.email],
        dry_run=False,
    )

    assert results[0].outcome == "PURGED"
    assert (await db_session.execute(select(User).where(User.id == purge_user.id))).scalars().first() is None
    assert (
        await db_session.execute(select(ExpertProfile).where(ExpertProfile.user_id == purge_user.id))
    ).scalars().first() is None
    assert (
        await db_session.execute(select(UserRole).where(UserRole.user_id == purge_user.id))
    ).scalars().first() is None
    assert (
        await db_session.execute(select(Notification).where(Notification.recipient_id == purge_user.id))
    ).scalars().first() is None
    assert (
        await db_session.execute(select(ExpertLinkToken).where(ExpertLinkToken.user_id == purge_user.id))
    ).scalars().first() is None

    await db_session.refresh(dept)
    assert dept.department_head_id is None

    # Audit log recorded with masked email
    audit = (
        await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_id == purge_user.id,
                AuditLog.action == "USER_PERMANENTLY_PURGED",
            )
        )
    ).scalars().first()
    assert audit is not None
    assert audit.previous_values["email_masked"] == "ts***@gmail.com"

    # Unrelated user completely untouched
    kept = (await db_session.execute(select(User).where(User.id == unrelated_user.id))).scalars().first()
    assert kept is not None
    assert kept.is_active is True


@pytest.mark.asyncio
async def test_anonymize_user_with_history_preserves_records_and_revokes_tokens(
    db_session: AsyncSession,
    client: AsyncClient,
):
    sender = await _create_user(
        db_session,
        email="sender@example.com",
        full_name="Question Sender",
        role_name="QUESTION_SENDER",
        is_active=True,
        account_status="ACTIVE",
        telegram_user_id="999000111",
    )
    expert_user = await _create_user(
        db_session,
        email="surafelikibeteiminet@gmail.com",
        full_name="sulafel kirubel",
        role_name="EXPERT",
        is_active=False,
        account_status="DEACTIVATED",
        phone_number="+251922334455",
        telegram_user_id="888777666",
        with_expert_profile=True,
    )
    exp_profile = (
        await db_session.execute(select(ExpertProfile).where(ExpertProfile.user_id == expert_user.id))
    ).scalars().first()
    dept = await _get_dept(db_session)

    # Create historical question, assignment, answer, and review
    q = Question(
        ticket_number="EMM-HIST-001",
        sender_id=sender.id,
        question_text="Historical question text",
        primary_department_id=dept.id,
        status="COMPLETED",
    )
    db_session.add(q)
    await db_session.flush()

    a = Assignment(
        question_id=q.id,
        expert_id=exp_profile.id,
        assignment_status="ACCEPTED",
    )
    db_session.add(a)

    ans = Answer(
        question_id=q.id,
        expert_id=exp_profile.id,
        answer_text="Preserved historical answer",
        answer_status="APPROVED",
    )
    db_session.add(ans)
    await db_session.flush()

    rev = AnswerReview(
        answer_id=ans.id,
        reviewer_id=expert_user.id,
        review_decision="APPROVED",
    )
    db_session.add(rev)
    await db_session.commit()

    expert_user_id = expert_user.id
    exp_profile_id = exp_profile.id
    q_id = q.id
    q_ticket = q.ticket_number
    a_id = a.id
    ans_id = ans.id
    rev_id = rev.id

    old_token = create_access_token(expert_user_id, token_version=expert_user.auth_version)

    results = await permanently_delete_deactivated_users(
        db_session,
        ["surafelikibeteiminet@gmail.com"],
        dry_run=False,
    )

    assert results[0].outcome == "ANONYMIZED_AND_REMOVED"

    # PII scrubbed, account disabled, auth_version incremented
    db_session.expire_all()
    updated = (await db_session.execute(select(User).where(User.id == expert_user_id))).scalars().first()
    assert updated is not None
    assert updated.email is None
    assert updated.hashed_password is None
    assert updated.phone_number is None
    assert updated.telegram_user_id is None
    assert updated.is_active is False
    assert updated.account_status == "DELETED"
    assert updated.auth_version == 2
    assert "sulafel" not in updated.full_name.lower()

    # Access rows removed
    assert (
        await db_session.execute(select(UserRole).where(UserRole.user_id == expert_user_id))
    ).scalars().first() is None
    assert (
        await db_session.execute(
            select(ExpertAvailability).where(ExpertAvailability.expert_id == exp_profile_id)
        )
    ).scalars().first() is None

    # Historical business records completely preserved
    assert (await db_session.execute(select(Question).where(Question.id == q_id))).scalars().first() is not None
    assert (await db_session.execute(select(Assignment).where(Assignment.id == a_id))).scalars().first() is not None
    preserved_ans = (await db_session.execute(select(Answer).where(Answer.id == ans_id))).scalars().first()
    assert preserved_ans is not None
    assert preserved_ans.answer_text == "Preserved historical answer"
    assert (await db_session.execute(select(AnswerReview).where(AnswerReview.id == rev_id))).scalars().first() is not None

    # Old JWT is rejected on both /users/me and /questions/ticket/{ticket}
    headers = {"Authorization": f"Bearer {old_token}"}
    me_resp = await client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert me_resp.status_code == 401
    ticket_resp = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{q_ticket}",
        headers=headers,
    )
    assert ticket_resp.status_code == 401

    # Cannot log in with old email or password
    login_resp = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": "surafelikibeteiminet@gmail.com", "password": "OldSecretPass123!"},
    )
    assert login_resp.status_code == 401


@pytest.mark.asyncio
async def test_active_account_is_skipped(db_session: AsyncSession):
    active_user = await _create_user(
        db_session,
        email="Abyssiniapychohead@gmail.com",
        full_name="Abyssinia hayilu",
        role_name="DEPARTMENT_HEAD",
        is_active=True,
        account_status="ACTIVE",
    )

    results = await permanently_delete_deactivated_users(
        db_session,
        ["Abyssiniapychohead@gmail.com"],
        dry_run=False,
    )
    assert results[0].outcome == "SKIPPED_ACTIVE"
    assert (await db_session.execute(select(User).where(User.id == active_user.id))).scalars().first() is not None


@pytest.mark.asyncio
async def test_default_target_emails_match_requested_four():
    normalized = {e.strip().lower() for e in DEFAULT_TARGET_EMAILS}
    assert normalized == {
        "natineelexpert@gmail.com",
        "tsegazeabfikre@gmail.com",
        "surafelikibeteiminet@gmail.com",
        "abyssiniapychohead@gmail.com",
    }


def test_cli_refuses_execute_without_confirmation_flag():
    script = Path(__file__).resolve().parent.parent.parent / "scripts" / "permanently_delete_deactivated_users.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--execute"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "PERMANENT_DELETE" in proc.stderr
