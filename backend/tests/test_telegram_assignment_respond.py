"""
Backend regression tests for Bug Fix 2:
  POST /assignments/{id}/telegram-respond

Verifies that:
1. Valid bot secret + matching telegram_id → assignment accepted in DB
2. Valid bot secret + matching telegram_id → assignment declined with reason in DB
3. Invalid bot secret → 401
4. Missing X-Telegram-User-Id → 400
5. Wrong telegram_id (not the expert) → 403
6. Second respond on already-accepted → 400 guard
7. Expert's question advances to IN_PROGRESS on accept
8. Expert's question reverts to WAITING_EXPERT on decline
"""
import pytest
from httpx import AsyncClient
from app.core.config import settings


# ---------------------------------------------------------------------------
# Shared test setup helpers
# ---------------------------------------------------------------------------

async def _admin_headers(client: AsyncClient) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _setup_expert_and_question(client: AsyncClient, admin_headers: dict, suffix: str):
    """Create a Psychology expert with a Telegram ID and an assigned question. Returns dict."""
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")

    tg_id = f"7788{suffix}"
    expert_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": f"tg_expert_{suffix}@church.et",
            "full_name": f"ባለሙያ {suffix}",
            "password": "ExpertPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [psych_dept["id"]],
            "telegram_user_id": tg_id,
        },
        headers=admin_headers,
    )
    assert expert_res.status_code == 201, expert_res.text
    expert_user_id = expert_res.json()["id"]

    experts = (await client.get(
        f"{settings.API_V1_STR}/users/experts", headers=admin_headers
    )).json()
    expert_profile = next(e for e in experts if e["user_full_name"] == f"ባለሙያ {suffix}")
    expert_profile_id = expert_profile["id"]

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={
            "question_text": f"ጭንቀትና {suffix} እንቅልፍ ማጣት ምን ያሳምናል?",
            "question_type": "TEXT",
        },
        headers=admin_headers,
    )
    assert q_res.status_code == 201, q_res.text
    q_id = q_res.json()["id"]

    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q_id, "expert_id": expert_profile_id, "assignment_method": "MANUAL"},
        headers=admin_headers,
    )
    assert assign_res.status_code == 201, assign_res.text
    assignment_id = assign_res.json()["id"]

    return {
        "assignment_id": assignment_id,
        "question_id": q_id,
        "expert_user_id": expert_user_id,
        "expert_profile_id": expert_profile_id,
        "telegram_id": tg_id,
        "department_id": psych_dept["id"],
    }


# ---------------------------------------------------------------------------
# Test 1 — Telegram accept updates assignment to ACCEPTED
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_accept_assignment(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "accept01")

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": ctx["telegram_id"],
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["assignment_status"] == "ACCEPTED"
    assert data["accepted_at"] is not None


# ---------------------------------------------------------------------------
# Test 2 — Telegram decline updates assignment to DECLINED with reason
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_decline_assignment(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "decline01")

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "DECLINE", "reason": "ጊዜ የለኝም"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": ctx["telegram_id"],
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["assignment_status"] == "DECLINED"
    assert "ጊዜ" in (data.get("decline_reason") or "")


# ---------------------------------------------------------------------------
# Test 3 — Invalid bot secret → 401
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_respond_invalid_secret(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "badsecret01")

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": "wrong-secret-value-123",
            "X-Telegram-User-Id": ctx["telegram_id"],
        },
    )
    assert res.status_code == 401


# ---------------------------------------------------------------------------
# Test 4 — Missing X-Telegram-User-Id → 400
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_respond_missing_user_id(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "noid01")

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert res.status_code == 400


# ---------------------------------------------------------------------------
# Test 5 — Wrong Telegram ID (not the expert) → 403
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_respond_wrong_user(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "wronguser01")

    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": "9999999999",  # Different Telegram ID
        },
    )
    assert res.status_code in (403, 404)


# ---------------------------------------------------------------------------
# Test 6 — Double respond → 400 guard
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_respond_double_accept_blocked(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "double01")

    headers = {
        "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
        "X-Telegram-User-Id": ctx["telegram_id"],
    }

    # First accept — should succeed
    res1 = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers=headers,
    )
    assert res1.status_code == 200

    # Second accept on same assignment — must be rejected
    res2 = await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers=headers,
    )
    assert res2.status_code == 400


# ---------------------------------------------------------------------------
# Test 7 — Question advances to IN_PROGRESS on accept
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_accept_advances_question_status(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "qstatus01")

    await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "ACCEPT"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": ctx["telegram_id"],
        },
    )

    q_res = await client.get(
        f"{settings.API_V1_STR}/questions/{ctx['question_id']}",
        headers=admin_headers,
    )
    assert q_res.status_code == 200
    assert q_res.json()["status"] == "IN_PROGRESS"


# ---------------------------------------------------------------------------
# Test 8 — Question reverts to WAITING_EXPERT on decline
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_telegram_decline_reverts_question_status(client: AsyncClient):
    admin_headers = await _admin_headers(client)
    ctx = await _setup_expert_and_question(client, admin_headers, "qstatus02")

    await client.post(
        f"{settings.API_V1_STR}/assignments/{ctx['assignment_id']}/telegram-respond",
        json={"action": "DECLINE", "reason": "ሌላ ጊዜ"},
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": ctx["telegram_id"],
        },
    )

    q_res = await client.get(
        f"{settings.API_V1_STR}/questions/{ctx['question_id']}",
        headers=admin_headers,
    )
    assert q_res.status_code == 200
    assert q_res.json()["status"] == "WAITING_EXPERT"
