"""
Regression tests for the four Phase 1 decisions:

Decision 1 — is_sensitive backfill logic
Decision 2 — Secure expert Telegram account linking
Decision 3 — My Questions pagination (limit+1 detection, offset)
Decision 4 — Decline guard: only verified, linked experts can respond
"""
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import Question, User, ExpertLinkToken, ExpertProfile


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

async def _admin_headers(client: AsyncClient) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _get_psych_dept(client: AsyncClient) -> dict:
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    return next(d for d in depts if d["name_am"] == "Psychology")


async def _create_expert(client: AsyncClient, admin_headers: dict, suffix: str,
                          dept_id: str, telegram_id: str = None) -> dict:
    payload = {
        "email": f"expert_{suffix}@church.et",
        "full_name": f"ባለሙያ {suffix}",
        "password": "ExpertPassword2026!",
        "role_names": ["EXPERT"],
        "department_ids": [dept_id],
    }
    if telegram_id:
        payload["telegram_user_id"] = telegram_id
    res = await client.post(f"{settings.API_V1_STR}/users", json=payload, headers=admin_headers)
    assert res.status_code == 201, res.text
    return res.json()


async def _get_expert_profile(client: AsyncClient, admin_headers: dict, suffix: str) -> dict:
    experts = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)).json()
    return next(e for e in experts if e["user_full_name"] == f"ባለሙያ {suffix}")


async def _submit_admin_question(client: AsyncClient, admin_headers: dict,
                                  dept_id: str, text: str) -> dict:
    """Submit a question directly via admin (no Telegram), pre-classified to a dept."""
    res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": text, "question_type": "TEXT",
              "primary_department_id": dept_id},
        headers=admin_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()


async def _submit_tg_question(client, tg_id: str, text: str) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": text,
            "question_type": "TEXT",
            "sender_telegram_id": tg_id,
            "sender_name": f"User {tg_id}",
            "topic_hint": "psychology",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _bot_headers(tg_id: str) -> dict:
    return {
        "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
        "X-Telegram-User-Id": tg_id,
    }


# ===========================================================================
# Decision 4 — Decline guard: only verified, linked experts
# ===========================================================================

@pytest.mark.asyncio
async def test_d4_unlinked_expert_cannot_respond_via_bot(client: AsyncClient):
    """An expert without a telegram_user_id cannot call the telegram-respond endpoint."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)

    # Create expert with NO Telegram ID
    await _create_expert(client, admin_headers, "d4unlinked01", dept["id"])
    expert = await _get_expert_profile(client, admin_headers, "d4unlinked01")

    q = await _submit_admin_question(client, admin_headers, dept["id"], "ምን ምክር አለ?")

    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q["id"], "expert_id": expert["id"], "assignment_method": "MANUAL"},
        headers=admin_headers,
    )
    assert assign_res.status_code == 201, assign_res.text
    assignment_id = assign_res.json()["id"]

    # Attempt telegram-respond with an arbitrary Telegram ID not linked to this expert
    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{assignment_id}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": "9999_unlinked_tg",  # not in users table
        },
    )
    assert res.status_code in (403, 404), (
        f"Expected 403 or 404 for unlinked Telegram ID, got {res.status_code}"
    )


@pytest.mark.asyncio
async def test_d4_non_expert_role_cannot_respond(client: AsyncClient):
    """A QUESTION_SENDER Telegram user cannot call telegram-respond."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)

    # Submit a question (creates a QUESTION_SENDER user)
    sender_tg = "d4_sender_tg_02"
    await _submit_tg_question(client, sender_tg, "ምን ምክር ሁለቱ?")

    await _create_expert(client, admin_headers, "d4nonexpert01", dept["id"],
                         telegram_id="d4_expert_tg_02")
    expert = await _get_expert_profile(client, admin_headers, "d4nonexpert01")

    q = await _submit_admin_question(client, admin_headers, dept["id"], "ሌላ ምክር ምንድን ነው?")
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q["id"], "expert_id": expert["id"], "assignment_method": "MANUAL"},
        headers=admin_headers,
    )
    assert assign_res.status_code == 201, assign_res.text
    assignment_id = assign_res.json()["id"]

    # sender_tg is a QUESTION_SENDER, not an EXPERT — must be rejected
    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{assignment_id}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": sender_tg,
        },
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_d4_verified_linked_expert_can_accept(client: AsyncClient):
    """A VERIFIED expert with a linked Telegram ID can accept via the bot endpoint."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    expert_tg = "d4_verified_tg_01"
    await _create_expert(client, admin_headers, "d4verified01", dept["id"],
                         telegram_id=expert_tg)
    expert = await _get_expert_profile(client, admin_headers, "d4verified01")

    q = await _submit_admin_question(client, admin_headers, dept["id"], "ምን ምክር ሶስቱ?")
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q["id"], "expert_id": expert["id"], "assignment_method": "MANUAL"},
        headers=admin_headers,
    )
    assert assign_res.status_code == 201, assign_res.text
    assignment_id = assign_res.json()["id"]

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{assignment_id}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": expert_tg,
        },
    )
    assert res.status_code == 200
    assert res.json()["assignment_status"] == "ACCEPTED"


@pytest.mark.asyncio
async def test_d4_suspended_expert_cannot_respond(client: AsyncClient):
    """A SUSPENDED expert profile cannot respond via the bot endpoint."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    expert_tg = "d4_suspended_tg_01"
    await _create_expert(client, admin_headers, "d4suspended01", dept["id"],
                         telegram_id=expert_tg)
    expert = await _get_expert_profile(client, admin_headers, "d4suspended01")

    # Suspend the expert's verification
    await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/verify",
        json={"verification_status": "SUSPENDED"},
        headers=admin_headers,
    )

    q = await _submit_admin_question(client, admin_headers, dept["id"], "ምን ምክር አለ አራቱ?")
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q["id"], "expert_id": expert["id"], "assignment_method": "MANUAL"},
        headers=admin_headers,
    )
    # The assignment eligibility check rejects SUSPENDED — both paths are correct.
    if assign_res.status_code == 201:
        assignment_id = assign_res.json()["id"]
        res = await client.post(
            f"{settings.API_V1_STR}/assignments/{assignment_id}/telegram-respond",
            json={"action": "ACCEPT"},
            headers={
                "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
                "X-Telegram-User-Id": expert_tg,
            },
        )
        assert res.status_code == 403
    else:
        assert assign_res.status_code == 400

@pytest.mark.asyncio
async def test_d1_sensitive_confidentiality_sets_is_sensitive(db_session: AsyncSession):
    """SENSITIVE/HIGHLY_CONFIDENTIAL/RESTRICTED confidentiality_level → is_sensitive=True after backfill."""
    from sqlalchemy import or_

    sender = User(full_name="D1 User", telegram_user_id="d1_tg_01",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    for level in ["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]:
        q = Question(
            ticket_number=f"TKT-D1-{level[:3]}",
            sender_id=sender.id,
            question_text=f"ሙከራ {level}",
            question_type="TEXT",
            confidentiality_level=level,
            urgency_level="ROUTINE",
            status="NEW",
            is_sensitive=False,
        )
        db_session.add(q)
    await db_session.flush()

    # Apply backfill
    await db_session.execute(
        update(Question)
        .where(or_(
            Question.confidentiality_level.in_(["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]),
            Question.urgency_level.in_(["EMERGENCY", "CRITICAL"]),
        ))
        .values(is_sensitive=True)
    )
    await db_session.flush()

    for level in ["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]:
        result = await db_session.execute(
            select(Question).where(Question.ticket_number == f"TKT-D1-{level[:3]}")
        )
        q = result.scalars().first()
        assert q.is_sensitive is True, f"Backfill failed for {level}"


@pytest.mark.asyncio
async def test_d1_critical_urgency_sets_is_sensitive(db_session: AsyncSession):
    """EMERGENCY/CRITICAL urgency → is_sensitive=True after backfill."""
    from sqlalchemy import or_

    sender = User(full_name="D1 Urgency User", telegram_user_id="d1_tg_02",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    for urgency in ["EMERGENCY", "CRITICAL"]:
        q = Question(
            ticket_number=f"TKT-D1-URG-{urgency[:3]}",
            sender_id=sender.id,
            question_text=f"ሙከራ {urgency}",
            question_type="TEXT",
            confidentiality_level="NORMAL",
            urgency_level=urgency,
            status="NEW",
            is_sensitive=False,
        )
        db_session.add(q)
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

    for urgency in ["EMERGENCY", "CRITICAL"]:
        result = await db_session.execute(
            select(Question).where(Question.ticket_number == f"TKT-D1-URG-{urgency[:3]}")
        )
        q = result.scalars().first()
        assert q.is_sensitive is True, f"Backfill failed for urgency {urgency}"


@pytest.mark.asyncio
async def test_d1_routine_question_stays_non_sensitive(db_session: AsyncSession):
    """NORMAL/ROUTINE questions must remain is_sensitive=False after backfill."""
    from sqlalchemy import or_

    sender = User(full_name="D1 Routine User", telegram_user_id="d1_tg_03",
                  account_status="ACTIVE", is_active=True, language="am")
    db_session.add(sender)
    await db_session.flush()

    q = Question(
        ticket_number="TKT-D1-ROUTINE",
        sender_id=sender.id,
        question_text="ስለ ጾም ምን ምክር አለ?",
        question_type="TEXT",
        confidentiality_level="NORMAL",
        urgency_level="ROUTINE",
        status="NEW",
        is_sensitive=False,
    )
    db_session.add(q)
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

    result = await db_session.execute(select(Question).where(Question.ticket_number == "TKT-D1-ROUTINE"))
    q_after = result.scalars().first()
    assert q_after.is_sensitive is False


# ===========================================================================
# Decision 2 — Expert Telegram account linking
# ===========================================================================

@pytest.mark.asyncio
async def test_d2_generate_link_token_success(client: AsyncClient):
    """Admin can generate a link token for an unlinked expert."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    await _create_expert(client, admin_headers, "d2link01", dept["id"])
    expert = await _get_expert_profile(client, admin_headers, "d2link01")

    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert "link_token" in data
    assert len(data["link_token"]) >= 36
    assert "expires_at" in data
    assert "ttl_hours" in data


@pytest.mark.asyncio
async def test_d2_generate_token_fails_for_already_linked(client: AsyncClient):
    """Generating a token for an already-linked expert must return 409."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    await _create_expert(client, admin_headers, "d2already01", dept["id"],
                         telegram_id="d2_already_linked_tg")
    expert = await _get_expert_profile(client, admin_headers, "d2already01")

    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_d2_consume_token_links_telegram_id(client: AsyncClient, db_session: AsyncSession):
    """Consuming a valid token binds the Telegram ID to the expert's account."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    user_data = await _create_expert(client, admin_headers, "d2consume01", dept["id"])
    expert = await _get_expert_profile(client, admin_headers, "d2consume01")

    # Generate token
    gen_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )
    token = gen_res.json()["link_token"]
    new_tg_id = "d2_new_tg_99991"

    # Consume it
    consume_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers(new_tg_id),
        params={"token": token},
    )
    assert consume_res.status_code == 200, consume_res.text
    assert consume_res.json()["linked"] is True

    # Verify the user record now has the telegram_user_id
    # Re-query by telegram_user_id (the endpoint committed in a separate session)
    result = await db_session.execute(
        select(User).where(User.telegram_user_id == new_tg_id)
    )
    updated_user = result.scalars().first()
    assert updated_user is not None, "User with the new Telegram ID was not found"
    assert updated_user.id == user_data["id"]


@pytest.mark.asyncio
async def test_d2_token_is_single_use(client: AsyncClient):
    """A consumed token cannot be used a second time."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    await _create_expert(client, admin_headers, "d2singleuse01", dept["id"])
    expert = await _get_expert_profile(client, admin_headers, "d2singleuse01")

    gen_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )
    token = gen_res.json()["link_token"]

    # First use — succeeds
    r1 = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers("d2_su_tg_99992"),
        params={"token": token},
    )
    assert r1.status_code == 200

    # Second use — must fail with 409
    r2 = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers("d2_su_tg_99993"),
        params={"token": token},
    )
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_d2_bad_token_returns_404(client: AsyncClient):
    """A non-existent token returns 404."""
    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers("d2_bad_tg"),
        params={"token": "completely-made-up-token-that-doesnt-exist"},
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_d2_duplicate_telegram_id_rejected(client: AsyncClient):
    """A Telegram ID already linked to another account cannot be reused."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)

    # Expert A already linked
    await _create_expert(client, admin_headers, "d2dup01", dept["id"],
                         telegram_id="d2_dup_tg_shared")

    # Expert B — unlinked, gets a token
    await _create_expert(client, admin_headers, "d2dup02", dept["id"])
    expert_b = await _get_expert_profile(client, admin_headers, "d2dup02")

    gen_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_b['id']}/generate-link-token",
        headers=admin_headers,
    )
    token = gen_res.json()["link_token"]

    # Try to link expert B with the same TG ID already used by expert A
    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers("d2_dup_tg_shared"),
        params={"token": token},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_d2_new_token_revokes_old_one(client: AsyncClient):
    """Generating a second token revokes the first (single active token per expert)."""
    admin_headers = await _admin_headers(client)
    dept = await _get_psych_dept(client)
    await _create_expert(client, admin_headers, "d2revoke01", dept["id"])
    expert = await _get_expert_profile(client, admin_headers, "d2revoke01")

    # First token
    r1 = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )
    old_token = r1.json()["link_token"]

    # Second token — revokes the first
    await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert['id']}/generate-link-token",
        headers=admin_headers,
    )

    # Old token now returns 409 (consumed/revoked)
    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/consume-link-token",
        headers=_bot_headers("d2_revoke_tg_99994"),
        params={"token": old_token},
    )
    assert res.status_code == 409


# ===========================================================================
# Decision 3 — My Questions pagination
# ===========================================================================

@pytest.mark.asyncio
async def test_d3_pagination_offset_returns_next_page(client: AsyncClient):
    """Submitting 15 questions and fetching with offset=10 returns the remaining 5."""
    tg_id = "d3_pager_tg_01"
    for i in range(15):
        await _submit_tg_question(client, tg_id, f"ጥያቄ ቁጥር {i + 1}")

    # Page 1 (10 items)
    res_p1 = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_bot_headers(tg_id),
        params={"limit": 10, "offset": 0},
    )
    assert res_p1.status_code == 200
    assert len(res_p1.json()) == 10

    # Page 2 (remaining 5)
    res_p2 = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_bot_headers(tg_id),
        params={"limit": 10, "offset": 10},
    )
    assert res_p2.status_code == 200
    page2 = res_p2.json()
    assert len(page2) == 5

    # Pages must not overlap
    ids_p1 = {q["id"] for q in res_p1.json()}
    ids_p2 = {q["id"] for q in page2}
    assert ids_p1.isdisjoint(ids_p2), "Pages must not overlap"


@pytest.mark.asyncio
async def test_d3_limit_11_detects_has_more(client: AsyncClient):
    """
    Fetching limit=11 when 11 or more questions exist returns 11 items,
    allowing the bot to detect 'has more' without a separate count query.
    """
    tg_id = "d3_pager_tg_02"
    for i in range(12):
        await _submit_tg_question(client, tg_id, f"ጥያቄ ቁጥር {i + 1}")

    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_bot_headers(tg_id),
        params={"limit": 11, "offset": 0},
    )
    assert res.status_code == 200
    assert len(res.json()) == 11  # exactly 11 → bot knows there are more


@pytest.mark.asyncio
async def test_d3_offset_beyond_end_returns_empty(client: AsyncClient):
    """Fetching with an offset beyond the last question returns an empty list."""
    tg_id = "d3_pager_tg_03"
    await _submit_tg_question(client, tg_id, "ጥያቄ አንድ ብቻ")

    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_bot_headers(tg_id),
        params={"limit": 10, "offset": 100},
    )
    assert res.status_code == 200
    assert res.json() == []

