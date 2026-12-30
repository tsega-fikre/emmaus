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
    ExpertProfile,
    Question,
    Role,
    User,
    UserRole,
)


async def _get_role(db: AsyncSession, name: str) -> Role:
    res = await db.execute(select(Role).where(Role.role_name == name))
    role = res.scalars().first()
    assert role is not None
    return role


async def _get_dept(db: AsyncSession) -> Department:
    res = await db.execute(select(Department))
    dept = res.scalars().first()
    assert dept is not None
    return dept


async def _create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    role_name: str,
    is_active: bool = True,
    account_status: str = "ACTIVE",
    with_expert_profile: bool = False,
    telegram_user_id: str | None = None,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        phone_number="+251911223344",
        telegram_user_id=telegram_user_id,
        hashed_password=get_password_hash("StrongPass123!"),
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
        db.add(
            ExpertProfile(
                user_id=user.id,
                professional_title="ባለሙያ",
                qualifications="Degree",
                experience="5 yrs",
                verification_status="VERIFIED",
                availability_status="AVAILABLE",
            )
        )
    await db.commit()
    await db.refresh(user)
    return user


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(user.id, token_version=user.auth_version)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role_name,with_expert",
    [
        ("EXPERT", True),
        ("DEPARTMENT_HEAD", False),
        ("SUB_ADMIN", False),
        ("SUPER_ADMIN", False),
    ],
)
async def test_super_admin_can_permanently_delete_other_roles(
    db_session: AsyncSession,
    client: AsyncClient,
    role_name: str,
    with_expert: bool,
):
    sa = await _create_user(
        db_session,
        email="sa_actor@example.com",
        full_name="Actor Super Admin",
        role_name="SUPER_ADMIN",
    )
    target = await _create_user(
        db_session,
        email=f"target_{role_name.lower()}@example.com",
        full_name=f"Target {role_name}",
        role_name=role_name,
        with_expert_profile=with_expert,
    )
    unrelated = await _create_user(
        db_session,
        email="unrelated_keep@example.com",
        full_name="Unrelated User",
        role_name="EXPERT",
        with_expert_profile=True,
    )

    resp = await client.delete(
        f"{settings.API_V1_STR}/users/{target.id}/permanent",
        headers=_auth_header(sa),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["user_id"] == target.id
    assert body["outcome"] == "PURGED"

    # Target completely removed
    assert (await db_session.execute(select(User).where(User.id == target.id))).scalars().first() is None
    # Audit log records actor
    audit = (
        await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_id == target.id,
                AuditLog.action == "USER_PERMANENTLY_PURGED",
            )
        )
    ).scalars().first()
    assert audit is not None
    assert audit.actor_id == sa.id

    # Unrelated user untouched
    kept = (await db_session.execute(select(User).where(User.id == unrelated.id))).scalars().first()
    assert kept is not None
    assert kept.is_active is True


@pytest.mark.asyncio
async def test_super_admin_cannot_delete_self(db_session: AsyncSession, client: AsyncClient):
    sa = await _create_user(
        db_session,
        email="sa_self@example.com",
        full_name="Self SA",
        role_name="SUPER_ADMIN",
    )
    resp = await client.delete(
        f"{settings.API_V1_STR}/users/{sa.id}/permanent",
        headers=_auth_header(sa),
    )
    assert resp.status_code == 400
    assert (await db_session.execute(select(User).where(User.id == sa.id))).scalars().first() is not None


@pytest.mark.asyncio
async def test_non_super_admin_roles_forbidden(db_session: AsyncSession, client: AsyncClient):
    target = await _create_user(
        db_session,
        email="victim@example.com",
        full_name="Victim",
        role_name="EXPERT",
    )
    for role_name in ("SUB_ADMIN", "DEPARTMENT_HEAD", "DEPUTY_HEAD", "EXPERT"):
        caller = await _create_user(
            db_session,
            email=f"caller_{role_name.lower()}@example.com",
            full_name=f"Caller {role_name}",
            role_name=role_name,
        )
        resp = await client.delete(
            f"{settings.API_V1_STR}/users/{target.id}/permanent",
            headers=_auth_header(caller),
        )
        assert resp.status_code == 403, f"Expected 403 for {role_name}, got {resp.status_code}"

    # Victim untouched
    assert (await db_session.execute(select(User).where(User.id == target.id))).scalars().first() is not None


@pytest.mark.asyncio
async def test_permanent_delete_with_history_anonymizes_hides_from_list_and_blocks_login(
    db_session: AsyncSession,
    client: AsyncClient,
):
    sa = await _create_user(
        db_session,
        email="sa_hist@example.com",
        full_name="SA Hist",
        role_name="SUPER_ADMIN",
    )
    sender = await _create_user(
        db_session,
        email="sender_hist@example.com",
        full_name="Sender Hist",
        role_name="QUESTION_SENDER",
        telegram_user_id="777111222",
    )
    exp_user = await _create_user(
        db_session,
        email="exp_hist@example.com",
        full_name="Expert With History",
        role_name="EXPERT",
        with_expert_profile=True,
        telegram_user_id="777333444",
    )
    exp_profile = (
        await db_session.execute(select(ExpertProfile).where(ExpertProfile.user_id == exp_user.id))
    ).scalars().first()
    dept = await _get_dept(db_session)

    q = Question(
        ticket_number="EMM-PERM-001",
        sender_id=sender.id,
        question_text="Question preserved forever",
        primary_department_id=dept.id,
        status="COMPLETED",
    )
    db_session.add(q)
    await db_session.flush()
    a = Assignment(question_id=q.id, expert_id=exp_profile.id, assignment_status="ACCEPTED")
    db_session.add(a)
    ans = Answer(question_id=q.id, expert_id=exp_profile.id, answer_text="Answer preserved", answer_status="APPROVED")
    db_session.add(ans)
    await db_session.flush()
    rev = AnswerReview(answer_id=ans.id, reviewer_id=exp_user.id, review_decision="APPROVED")
    db_session.add(rev)
    await db_session.commit()

    old_exp_headers = _auth_header(exp_user)
    exp_user_id = exp_user.id
    q_id, a_id, ans_id, rev_id = q.id, a.id, ans.id, rev.id

    resp = await client.delete(
        f"{settings.API_V1_STR}/users/{exp_user_id}/permanent",
        headers=_auth_header(sa),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["outcome"] == "ANONYMIZED_AND_REMOVED"
    assert body["historical_records_preserved"] >= 2

    # Hidden from normal users list
    list_resp = await client.get(f"{settings.API_V1_STR}/users", headers=_auth_header(sa))
    assert list_resp.status_code == 200
    listed_ids = {u["id"] for u in list_resp.json()}
    assert exp_user_id not in listed_ids
    assert sa.id in listed_ids

    # Hidden from Experts directory, department expert list, and workload summary
    experts_resp = await client.get(f"{settings.API_V1_STR}/users/experts", headers=_auth_header(sa))
    assert experts_resp.status_code == 200
    assert exp_user_id not in {e["user_id"] for e in experts_resp.json()}

    dept_experts_resp = await client.get(
        f"{settings.API_V1_STR}/users/experts?department_id={dept.id}",
        headers=_auth_header(sa),
    )
    assert dept_experts_resp.status_code == 200
    assert exp_user_id not in {e["user_id"] for e in dept_experts_resp.json()}

    workload_resp = await client.get(
        f"{settings.API_V1_STR}/users/experts/workload-summary",
        headers=_auth_header(sa),
    )
    assert workload_resp.status_code == 200
    assert exp_profile.id not in {e["expert_id"] for e in workload_resp.json()}

    # Cannot be selected for a new assignment
    q2 = Question(
        ticket_number="EMM-PERM-002",
        sender_id=sender.id,
        question_text="New question",
        primary_department_id=dept.id,
        status="WAITING_EXPERT",
    )
    db_session.add(q2)
    await db_session.commit()
    assign_resp = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q2.id, "expert_id": exp_profile.id},
        headers=_auth_header(sa),
    )
    assert assign_resp.status_code in (400, 403)

    # Excluded from dashboard verified experts count
    metrics_resp = await client.get(f"{settings.API_V1_STR}/analytics/dashboard", headers=_auth_header(sa))
    assert metrics_resp.status_code == 200
    assert metrics_resp.json()["total_experts"] == 0

    # Historical records intact
    assert (await db_session.execute(select(Question).where(Question.id == q_id))).scalars().first() is not None
    assert (await db_session.execute(select(Assignment).where(Assignment.id == a_id))).scalars().first() is not None
    assert (await db_session.execute(select(Answer).where(Answer.id == ans_id))).scalars().first() is not None
    assert (await db_session.execute(select(AnswerReview).where(AnswerReview.id == rev_id))).scalars().first() is not None

    # Old JWT invalidated
    assert (await client.get(f"{settings.API_V1_STR}/users/me", headers=old_exp_headers)).status_code == 401
    assert (
        await client.get(f"{settings.API_V1_STR}/questions/ticket/EMM-PERM-001", headers=old_exp_headers)
    ).status_code == 401

    # Login impossible
    login_resp = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": "exp_hist@example.com", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 401
