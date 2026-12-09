"""
Backend regression tests for Bug Fix 3:
  GET /questions/telegram/my

Verifies:
1. Valid credentials + existing questions → returns sender's questions only
2. Valid credentials + no questions yet → returns empty list (not 404)
3. Unknown Telegram ID (new user) → returns empty list
4. Invalid bot secret → 401
5. Missing X-Telegram-User-Id → 400
6. Cross-user isolation: Telegram user A cannot see Telegram user B's questions
7. Limit and offset parameters respected
"""
import pytest
from httpx import AsyncClient
from app.core.config import settings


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


async def _submit_telegram_question(client: AsyncClient, telegram_id: str, text: str, topic: str = "faith") -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": text,
            "question_type": "TEXT",
            "sender_telegram_id": telegram_id,
            "sender_name": f"ተጠቃሚ {telegram_id}",
            "topic_hint": topic,
        },
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _my_questions_headers(telegram_id: str) -> dict:
    return {
        "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
        "X-Telegram-User-Id": telegram_id,
    }


# ---------------------------------------------------------------------------
# Test 1 — Returns the sender's own questions
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_returns_own_questions(client: AsyncClient):
    tg_id = "8800001"
    q1 = await _submit_telegram_question(client, tg_id, "ጥያቄ አንድ ምን ሊሆን ይችላል?")
    q2 = await _submit_telegram_question(client, tg_id, "ጥያቄ ሁለት ምን ሊሆን ይችላል?")

    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers(tg_id),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 2
    ticket_numbers = {q["ticket_number"] for q in data}
    assert q1["ticket_number"] in ticket_numbers
    assert q2["ticket_number"] in ticket_numbers


# ---------------------------------------------------------------------------
# Test 2 — Returns empty list when sender has no questions yet
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_empty_for_new_user(client: AsyncClient):
    # First submit one question to ensure the user record exists
    tg_id = "8800002"
    await _submit_telegram_question(client, tg_id, "ሰላም ጥያቄ ሶስት")

    # Now query a completely different Telegram ID that has never sent anything
    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers("9999999"),  # never used
    )
    assert res.status_code == 200, res.text
    assert res.json() == []


# ---------------------------------------------------------------------------
# Test 3 — Unknown Telegram ID returns empty list (not 404)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_unknown_tg_id_returns_empty(client: AsyncClient):
    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers("0000000"),
    )
    assert res.status_code == 200
    assert res.json() == []


# ---------------------------------------------------------------------------
# Test 4 — Invalid bot secret → 401
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_invalid_secret(client: AsyncClient):
    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers={
            "X-Bot-Service-Secret": "wrong-secret-value",
            "X-Telegram-User-Id": "8800003",
        },
    )
    assert res.status_code == 401


# ---------------------------------------------------------------------------
# Test 5 — Missing X-Telegram-User-Id → 400
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_missing_user_id(client: AsyncClient):
    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert res.status_code == 400


# ---------------------------------------------------------------------------
# Test 6 — Cross-user isolation: user A cannot see user B's questions
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_cross_user_isolation(client: AsyncClient):
    tg_a = "8800010"
    tg_b = "8800011"

    q_a = await _submit_telegram_question(client, tg_a, "ጥያቄ ሀ ምን ሊሆን ይችላል?")
    q_b = await _submit_telegram_question(client, tg_b, "ጥያቄ ለ ምን ሊሆን ይችላል?")

    # User A queries their own questions
    res_a = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers(tg_a),
    )
    assert res_a.status_code == 200
    tickets_a = {q["ticket_number"] for q in res_a.json()}
    assert q_a["ticket_number"] in tickets_a
    assert q_b["ticket_number"] not in tickets_a

    # User B queries their own questions
    res_b = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers(tg_b),
    )
    assert res_b.status_code == 200
    tickets_b = {q["ticket_number"] for q in res_b.json()}
    assert q_b["ticket_number"] in tickets_b
    assert q_a["ticket_number"] not in tickets_b


# ---------------------------------------------------------------------------
# Test 7 — Limit parameter is respected
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_my_telegram_questions_limit_respected(client: AsyncClient):
    tg_id = "8800020"
    for i in range(5):
        await _submit_telegram_question(client, tg_id, f"ጥያቄ ቁጥር {i + 1} ምንድን ነው?")

    res = await client.get(
        f"{settings.API_V1_STR}/questions/telegram/my",
        headers=_my_questions_headers(tg_id),
        params={"limit": 3},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 3

    # Most recent first
    assert data[0]["created_at"] >= data[1]["created_at"]
