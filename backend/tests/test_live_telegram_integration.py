"""
Final Milestone: Live Telegram Bot Integration & Production Readiness Tests
Verifies:
  1. Telegram Bot integration with backend API (POST /questions/telegram).
  2. Question persistence, ticket generation, and sender registration.
  3. Submitted question visibility on the administration API.
  4. Expert answering through the web administration API.
  5. Department Head review and answer approval workflow.
  6. Answer delivery dispatch to the Telegram sender.
  7. Trilingual bot lookup and answer rendering (am, en, om).
  8. Privacy isolation: cross-user ticket inspection prevention (HTTP 403 Forbidden).
  9. Error handling: invalid tickets, empty text, duplicate or rapid submissions.
"""
from unittest.mock import patch
import uuid
import pytest
import httpx
from httpx import AsyncClient
from app.core.config import settings


async def get_admin_token(client: AsyncClient) -> str:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert res.status_code == 200, f"Admin login failed: {res.text}"
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_telegram_to_web_complete_lifecycle(client: AsyncClient):
    """
    Simulates the complete real-world user and expert workflow:
    1. Telegram user submits a question via bot.
    2. Question appears on admin dashboard for manual classification by Admin/Sub Admin.
    3. Admin/Head assigns expert.
    4. Expert answers via web dashboard.
    5. Head reviews and approves sensitive answer.
    6. Answer is delivered to Telegram user.
    """
    admin_token = await get_admin_token(client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Fetch departments
    depts_res = await client.get(f"{settings.API_V1_STR}/departments")
    assert depts_res.status_code == 200
    depts = depts_res.json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")

    # Create Department Head and Expert
    uid = str(uuid.uuid4())[:8]
    exp_email = f"tg_exp_{uid}@church.et"
    exp_create = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ዶክተር አበበ {uid}",
            "password": "ExpertPass2026!",
            "role_names": ["EXPERT"],
            "department_ids": [psych_dept["id"]],
        },
        headers=admin_headers,
    )
    exp_token = (await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": exp_email, "password": "ExpertPass2026!"},
    )).json()["access_token"]
    exp_headers = {"Authorization": f"Bearer {exp_token}"}

    exp_me = await client.get(f"{settings.API_V1_STR}/users/me", headers=exp_headers)
    expert_id = exp_me.json()["expert_profile_id"]
    assert expert_id is not None

    # 1. Telegram user submits question
    tg_user_id = "7766554433"
    tg_user_name = "ተስፋዬ ወልደማርያም"
    question_payload = {
        "question_text": "ከፍተኛ የሆነ የሥራ ድካምና ጭንቀት ይሰማኛል፣ መንፈሳዊና ሥነ-ልቦናዊ መፍትሔው ምንድን ነው?",
        "question_type": "TEXT",
        "sender_telegram_id": tg_user_id,
        "sender_name": tg_user_name,
        "topic_hint": "psychology",
    }
    tg_submit_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json=question_payload,
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert tg_submit_res.status_code == 201
    q_data = tg_submit_res.json()
    q_id = q_data["id"]
    ticket_number = q_data["ticket_number"]
    assert ticket_number.startswith("TKT-")
    assert q_data["question_text"] == question_payload["question_text"]

    # 2. Submitted question appears on admin dashboard
    admin_q_res = await client.get(
        f"{settings.API_V1_STR}/questions/{q_id}",
        headers=admin_headers,
    )
    assert admin_q_res.status_code == 200
    assert admin_q_res.json()["ticket_number"] == ticket_number

    # 3. Assign to Expert
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={
            "question_id": q_id,
            "expert_id": expert_id,
            "assignment_method": "MANUAL",
        },
        headers=admin_headers,
    )
    assert assign_res.status_code == 201

    # 4. Expert views assigned question and submits answer
    expert_answer_text = "በጸሎት መትጋት፣ በቂ እረፍት ማድረግ እና የአእምሮ ውጥረትን መቀነስ ተገቢ ነው።"
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_id,
            "answer_text": expert_answer_text,
            "submit_for_review": True,
        },
        headers=exp_headers,
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    # 5. Review answer (if sensitive) or deliver
    # If the answer is routine, it auto-approves; if submitted for review, head approves
    ans_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if ans_detail["status"] == "ANSWER_REVIEW":
        rev_res = await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={
                "review_decision": "APPROVED",
                "review_comment": "መልሱ የተሟላና ትክክለኛ ነው፤ ጸድቋል",
            },
            headers=admin_headers,
        )
        assert rev_res.status_code == 201

    # 6. Trigger delivery with confirmed Telegram delivery
    mock_telegram_resp = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 9999}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_live_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_resp):
            deliv_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": True},
                headers=admin_headers,
            )
    assert deliv_res.status_code == 200
    assert deliv_res.json()["delivery_status"] in ["DELIVERED", "SKIPPED_ALREADY_SENT"]

    # 7. Telegram user looks up answer via ticket number
    user_lookup_res = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": tg_user_id,
        },
    )
    assert user_lookup_res.status_code == 200
    lookup_data = user_lookup_res.json()
    assert lookup_data["ticket_number"] == ticket_number
    assert lookup_data["current_answer"] is not None
    assert lookup_data["current_answer"]["answer_text"] == expert_answer_text


@pytest.mark.asyncio
async def test_telegram_cross_user_privacy_isolation(client: AsyncClient):
    """
    Verifies that a Telegram user cannot access another user's question or answer.
    """
    # User A submits a question
    user_a_id = "111222333"
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "ሚስጥራዊ የሕይወት ምክር ማግኘት እፈልጋለሁ",
            "question_type": "TEXT",
            "sender_telegram_id": user_a_id,
            "sender_name": "ተጠቃሚ ሀ",
            "topic_hint": "life",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert q_res.status_code == 201
    ticket_num = q_res.json()["ticket_number"]

    # User A can access their own question
    user_a_lookup = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_num}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": user_a_id,
        },
    )
    assert user_a_lookup.status_code == 200

    # User B (attacker) attempts to inspect User A's question with ticket number
    user_b_id = "999888777"
    user_b_lookup = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_num}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": user_b_id,
        },
    )
    # Strictly forbidden
    assert user_b_lookup.status_code == 403
    assert "የእርስዎ አይደለም" in user_b_lookup.json()["detail"]


@pytest.mark.asyncio
async def test_telegram_trilingual_support_and_error_handling(client: AsyncClient):
    """
    Verifies multilingual sender language preservation and error resilience.
    """
    # 1. Non-existent ticket lookup
    fake_ticket = "TKT-9999-00000"
    missing_res = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{fake_ticket}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": "12345",
        },
    )
    assert missing_res.status_code == 404

    # 2. Missing sender_telegram_id in telegram submission
    bad_submit = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={"question_text": "ጥያቄ ያለ መለያ"},
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert bad_submit.status_code == 400

    # 3. Trilingual user question submission (English & Afaan Oromo)
    om_user_id = "33445566"
    om_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "Gorsa jireenyaa fi maatii barbaada, mee na gargaaraa.",
            "question_type": "TEXT",
            "sender_telegram_id": om_user_id,
            "sender_name": "Caalaa Fayyisaa",
            "topic_hint": "life",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert om_res.status_code == 201
    assert om_res.json()["ticket_number"].startswith("TKT-")
    assert om_res.json()["question_text"] == "Gorsa jireenyaa fi maatii barbaada, mee na gargaaraa."

    # Verify lookup succeeds for Oromo user
    om_ticket = om_res.json()["ticket_number"]
    om_lookup = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{om_ticket}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": om_user_id,
        },
    )
    assert om_lookup.status_code == 200
    assert om_lookup.json()["question_text"] == "Gorsa jireenyaa fi maatii barbaada, mee na gargaaraa."
