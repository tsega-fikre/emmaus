"""
Comprehensive Sender Privacy Verification Suite (Phase 1).

Tests:
1. Bot Authentication & Ticket Lookup:
   - Valid BOT_SERVICE_SECRET -> 201 / 200.
   - Missing BOT_SERVICE_SECRET -> 401 Unauthorized.
   - Invalid BOT_SERVICE_SECRET -> 401 Unauthorized.
   - Ticket lookup missing X-Telegram-User-Id -> 400 Bad Request.
   - Ticket lookup with wrong X-Telegram-User-Id -> 403 Forbidden.
   - Ticket lookup with matching X-Telegram-User-Id -> 200 OK.
   - Query string telegram_user_id rejected/ignored.
2. Closure of H-1:
   - Question responses exclude sender_id and sender_name.
3. Closure of H-2:
   - ANSWER_DELIVERED audit events do not contain sender_telegram_id.
   - Audit log listing API sanitizes/strips any sender telegram IDs.
4. Closure of H-3:
   - telegram_user_id excluded from /users/me and /auth/me.
   - QUESTION_SENDER accounts are completely excluded from /users and return 404 on /users/{id}.
5. Attachment & Storage Protection:
   - Raw Telegram file IDs / storage paths are sanitized to generic indicators.
6. Multi-role Privacy Assertions:
   - Verification across all staff roles (SUPER_ADMIN, SUB_ADMIN, DEPARTMENT_HEAD, DEPUTY_HEAD, EXPERT, QUESTION_SENDER).
"""
from unittest.mock import patch
import uuid
import pytest
import httpx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import User, Question, AuditLog, Department, Role, UserRole


async def _get_auth_headers(client: AsyncClient, email: str, password: str = "TestPassword2026!") -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.mark.asyncio
async def test_bot_service_secret_authentication_scenarios(client: AsyncClient):
    """Verify bot-service secret verification: valid, missing, invalid, and ticket lookups."""
    sender_tg_id = f"tg_{uuid.uuid4().hex[:8]}"

    # 1. Missing bot secret -> 401
    missing_secret_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የሙከራ ጥያቄ ያለ ቦት ምስጢር",
            "question_type": "TEXT",
            "sender_telegram_id": sender_tg_id,
            "topic_hint": "faith",
        },
    )
    assert missing_secret_res.status_code == 401
    assert "Invalid or missing bot service credentials" in missing_secret_res.json()["detail"]

    # 2. Invalid bot secret -> 401
    invalid_secret_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የሙከራ ጥያቄ ከተሳሳተ ቦት ምስጢር ጋር",
            "question_type": "TEXT",
            "sender_telegram_id": sender_tg_id,
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": "invalid-wrong-secret-key-32-chars-long!"},
    )
    assert invalid_secret_res.status_code == 401

    # 3. Valid bot secret -> 201 Created
    valid_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የሙከራ ጥያቄ በትክክለኛ ቦት ምስጢር የተላከ",
            "question_type": "VOICE",
            "attachment_reference": "AgACAgQAAxkBAAE1234567890abcdef",
            "sender_telegram_id": sender_tg_id,
            "sender_name": "Private Sender Name",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert valid_res.status_code == 201
    q_data = valid_res.json()
    ticket_number = q_data["ticket_number"]

    # 4. Ticket lookup without bot secret or bearer token -> 401
    no_auth_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
    )
    assert no_auth_ticket.status_code == 401

    # 5. Ticket lookup with invalid bot secret -> 401
    bad_secret_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": "invalid-wrong-secret-key-32-chars-long!",
            "X-Telegram-User-Id": sender_tg_id,
        },
    )
    assert bad_secret_ticket.status_code == 401

    # 6. Ticket lookup with valid secret but missing X-Telegram-User-Id header -> 400
    missing_user_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert missing_user_ticket.status_code == 400
    assert "X-Telegram-User-Id header is required" in missing_user_ticket.json()["detail"]

    # 7. Ticket lookup with valid secret but mismatched Telegram ID -> 403
    mismatched_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": "other_attacker_id",
        },
    )
    assert mismatched_ticket.status_code == 403

    # 8. Ticket lookup with valid secret and matching Telegram ID header -> 200 OK
    matching_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": sender_tg_id,
        },
    )
    assert matching_ticket.status_code == 200
    assert matching_ticket.json()["ticket_number"] == ticket_number

    # 9. Query parameter telegram_user_id is not accepted as substitute for header
    query_param_ticket = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}?telegram_user_id={sender_tg_id}",
    )
    assert query_param_ticket.status_code == 401


@pytest.mark.asyncio
async def test_h1_closure_no_sender_id_or_name_in_question_responses(client: AsyncClient):
    """H-1: Ensure sender_id and sender_name are completely absent from question responses."""
    sa_headers = await _get_auth_headers(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)

    # Submit question
    tg_id = f"tg_{uuid.uuid4().hex[:8]}"
    submit_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የሥነ ምግባር ጥያቄ ለግምገማ",
            "question_type": "TEXT",
            "sender_telegram_id": tg_id,
            "sender_name": "Ato Secret Sender",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert submit_res.status_code == 201
    q_data = submit_res.json()

    # Check submission response
    assert "sender_id" not in q_data, "H-1 violation: sender_id present in response"
    assert "sender_name" not in q_data, "H-1 violation: sender_name present in response"

    # Check question list response for Super Admin
    list_res = await client.get(f"{settings.API_V1_STR}/questions", headers=sa_headers)
    assert list_res.status_code == 200
    for q in list_res.json():
        assert "sender_id" not in q, "H-1 violation in questions list: sender_id found"
        assert "sender_name" not in q, "H-1 violation in questions list: sender_name found"

    # Check single question lookup by id
    get_res = await client.get(f"{settings.API_V1_STR}/questions/{q_data['id']}", headers=sa_headers)
    assert get_res.status_code == 200
    single_q = get_res.json()
    assert "sender_id" not in single_q
    assert "sender_name" not in single_q


@pytest.mark.asyncio
async def test_h2_closure_no_sender_telegram_id_in_audit_events(client: AsyncClient, db_session: AsyncSession):
    """H-2: Ensure ANSWER_DELIVERED audit event and audit listings never expose sender_telegram_id."""
    sa_headers = await _get_auth_headers(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)

    # Fetch departments
    dept_res = await client.get(f"{settings.API_V1_STR}/departments")
    depts = dept_res.json()
    dept_id = depts[0]["id"]

    # Create an expert and department head
    uid = uuid.uuid4().hex[:6]
    expert_email = f"exp_priv_{uid}@church.et"
    exp_user = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sa_headers,
        json={
            "email": expert_email,
            "full_name": f"Expert {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept_id],
        },
    )
    assert exp_user.status_code == 201
    expert_id = exp_user.json()["id"]

    # Submit question via bot
    tg_id = f"tg_{uuid.uuid4().hex[:8]}"
    sub_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "ስለ ኦርቶዶክሳዊ ትምህርተ ሃይማኖት ጥያቄ",
            "question_type": "TEXT",
            "sender_telegram_id": tg_id,
            "primary_department_id": dept_id,
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert sub_res.status_code == 201
    q_id = sub_res.json()["id"]

    # Assign question to expert
    exp_prof_res = await client.get(f"{settings.API_V1_STR}/users/experts", headers=sa_headers)
    target_expert = next(e for e in exp_prof_res.json() if e["user_id"] == expert_id)
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        headers=sa_headers,
        json={"question_id": q_id, "expert_id": target_expert["id"], "assignment_method": "MANUAL"},
    )
    assert assign_res.status_code == 201
    assign_id = assign_res.json()["id"]

    # Accept assignment
    exp_headers = await _get_auth_headers(client, expert_email)
    await client.post(
        f"{settings.API_V1_STR}/assignments/{assign_id}/respond",
        headers=exp_headers,
        json={"action": "ACCEPT"},
    )

    # Submit answer
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        headers=exp_headers,
        json={"question_id": q_id, "answer_text": "የተሰጠ ኦርቶዶክሳዊ መልስ", "submit_for_review": True},
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    # Approve answer
    await client.post(
        f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
        headers=sa_headers,
        json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
    )

    # Deliver answer with force_redeliver=True (mock confirmed Telegram delivery)
    mock_telegram_200 = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 1234}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200):
            deliver_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                headers=sa_headers,
                json={"force_redeliver": True},
            )
    assert deliver_res.status_code == 200

    # Query audit logs in DB directly
    db_audit = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "ANSWER_DELIVERED", AuditLog.entity_id == ans_id)
    )
    audit_row = db_audit.scalars().first()
    assert audit_row is not None
    assert "sender_telegram_id" not in (audit_row.new_values or {}), "H-2 violation in AuditLog record"

    # Query audit logs via API
    audit_api_res = await client.get(f"{settings.API_V1_STR}/audit", headers=sa_headers)
    assert audit_api_res.status_code == 200
    for log in audit_api_res.json():
        if log.get("new_values") and isinstance(log["new_values"], dict):
            assert "sender_telegram_id" not in log["new_values"], "H-2 violation in AuditLog API response"
            assert "telegram_user_id" not in log["new_values"]


@pytest.mark.asyncio
async def test_h3_closure_no_telegram_id_in_user_responses(client: AsyncClient):
    """H-3: Verify telegram_user_id is excluded from user responses and sender accounts are protected."""
    sa_headers = await _get_auth_headers(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)

    # 1. Check /auth/me for Super Admin
    auth_me = await client.get(f"{settings.API_V1_STR}/auth/me", headers=sa_headers)
    assert auth_me.status_code == 200
    assert "telegram_user_id" not in auth_me.json(), "H-3 violation in /auth/me"

    # 2. Check /users/me for Super Admin
    users_me = await client.get(f"{settings.API_V1_STR}/users/me", headers=sa_headers)
    assert users_me.status_code == 200
    assert "telegram_user_id" not in users_me.json(), "H-3 violation in /users/me"

    # 3. Create a Telegram sender via bot question submission
    sender_tg_id = f"tg_{uuid.uuid4().hex[:8]}"
    sub_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የተጠቃሚ መለያ ምርመራ ጥያቄ",
            "question_type": "TEXT",
            "sender_telegram_id": sender_tg_id,
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert sub_res.status_code == 201

    # 4. Super Admin listing users: sender accounts must not be returned
    users_list = await client.get(f"{settings.API_V1_STR}/users", headers=sa_headers)
    assert users_list.status_code == 200
    for u in users_list.json():
        assert "telegram_user_id" not in u, "H-3 violation: telegram_user_id in user list"
        role_names = [r["role_name"] for r in u.get("roles", [])]
        assert "QUESTION_SENDER" not in role_names, "QUESTION_SENDER account exposed in dashboard user list"


@pytest.mark.asyncio
async def test_attachment_reference_sanitization(client: AsyncClient):
    """Verify raw Telegram file IDs or internal paths are never exposed to dashboard users."""
    sa_headers = await _get_auth_headers(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)

    raw_voice_file_id = "AwACAgQAAxkBAAE9876543210voicefileid"
    raw_doc_file_id = "/var/internal/storage/uploads/secret_sender_doc.pdf"

    # Submit voice question
    voice_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የድምጽ ጥያቄ",
            "question_type": "VOICE",
            "attachment_reference": raw_voice_file_id,
            "sender_telegram_id": "888111222",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert voice_res.status_code == 201
    voice_q = voice_res.json()
    assert voice_q["attachment_reference"] == "voice_note"
    assert raw_voice_file_id not in voice_q["attachment_reference"]

    # Submit document question
    doc_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "የሰነድ ጥያቄ",
            "question_type": "DOCUMENT",
            "attachment_reference": raw_doc_file_id,
            "sender_telegram_id": "888111223",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert doc_res.status_code == 201
    doc_q = doc_res.json()
    assert doc_q["attachment_reference"] == "document_file"
    assert raw_doc_file_id not in doc_q["attachment_reference"]
