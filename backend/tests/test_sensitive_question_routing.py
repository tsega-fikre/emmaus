"""
Regression tests for sensitive/restricted question routing through the review gate.

Verifies that ALL confidentiality levels and urgency levels that require human
review NEVER auto-approve an answer and NEVER trigger automatic Telegram delivery.

Covers every branch of the is_sensitive check in answers.py:
  - confidentiality_level = RESTRICTED   (AI triage output — was the broken case)
  - confidentiality_level = SENSITIVE
  - confidentiality_level = HIGHLY_CONFIDENTIAL
  - urgency_level = EMERGENCY
  - urgency_level = CRITICAL

Also verifies that NORMAL confidentiality / ROUTINE urgency still auto-approves,
so we can be sure the gate is not over-blocking.
"""
import uuid
import pytest
from unittest.mock import patch
from httpx import AsyncClient
from sqlalchemy import update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import Question as QuestionModel


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

async def _admin_headers(client: AsyncClient) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert res.status_code == 200, f"Admin login failed: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _create_expert_and_question(
    client: AsyncClient,
    admin_headers: dict,
    telegram_user_id: str = "5566778899",
) -> tuple[str, str, dict]:
    """
    Returns (question_id, expert_profile_id, expert_headers).
    Creates a Telegram question routed to the first available department,
    then creates an EXPERT user in that department and assigns the question.
    """
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept = depts[0]

    uid = str(uuid.uuid4())[:8]
    email = f"sens_expert_{uid}@church.et"

    create_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": email,
            "full_name": f"ሊቅ {uid}",
            "password": "ExpertPass2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept["id"]],
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201, f"Expert creation failed: {create_res.text}"

    exp_token = (
        await client.post(
            f"{settings.API_V1_STR}/auth/login",
            data={"username": email, "password": "ExpertPass2026!"},
        )
    ).json()["access_token"]
    exp_headers = {"Authorization": f"Bearer {exp_token}"}

    exp_me = (await client.get(f"{settings.API_V1_STR}/users/me", headers=exp_headers)).json()
    expert_profile_id = exp_me["expert_profile_id"]

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": f"ሚስጥራዊ ጥያቄ {uid}",
            "question_type": "TEXT",
            "sender_telegram_id": telegram_user_id,
            "sender_name": f"ተጠቃሚ {uid}",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert q_res.status_code == 201, f"Question creation failed: {q_res.text}"
    q_id = q_res.json()["id"]

    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={
            "question_id": q_id,
            "expert_id": expert_profile_id,
            "assignment_method": "MANUAL",
        },
        headers=admin_headers,
    )
    assert assign_res.status_code == 201, f"Assignment failed: {assign_res.text}"

    return q_id, expert_profile_id, exp_headers


async def _force_question_confidentiality(
    db_session: AsyncSession,
    q_id: str,
    confidentiality_level: str = "NORMAL",
    urgency_level: str = "ROUTINE",
) -> None:
    """Directly sets confidentiality and urgency on the question row."""
    await db_session.execute(
        sa_update(QuestionModel)
        .where(QuestionModel.id == q_id)
        .values(
            confidentiality_level=confidentiality_level,
            urgency_level=urgency_level,
        )
    )
    await db_session.commit()


async def _submit_answer(
    client: AsyncClient,
    q_id: str,
    exp_headers: dict,
    answer_text: str = "የሚስጥር ምላሽ",
) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_id,
            "answer_text": answer_text,
            "submit_for_review": True,
        },
        headers=exp_headers,
    )
    assert res.status_code == 201, f"Answer submission failed: {res.text}"
    return res.json()


# ---------------------------------------------------------------------------
# Tests: each sensitive case must go to ANSWER_REVIEW, not auto-approve
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_restricted_confidentiality_requires_review(
    client: AsyncClient, db_session: AsyncSession
):
    """
    RESTRICTED (set by AI triage on sensitive questions) must route to review.
    This was the broken case fixed in the previous audit — this test is a regression guard.
    """
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(client, admin_headers)

    await _force_question_confidentiality(db_session, q_id, confidentiality_level="RESTRICTED")

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(client, q_id, exp_headers)

    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW", (
        "RESTRICTED question must go to SUBMITTED_FOR_REVIEW, not auto-approve. "
        "If this fails the sensitivity gate is broken."
    )
    assert ans_data["sent_at"] is None, "sent_at must not be set before review"
    mock_task.delay.assert_not_called()

    q_detail = (
        await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)
    ).json()
    assert q_detail["status"] == "ANSWER_REVIEW", (
        "Question status must be ANSWER_REVIEW while awaiting human review"
    )


@pytest.mark.asyncio
async def test_sensitive_confidentiality_requires_review(
    client: AsyncClient, db_session: AsyncSession
):
    """SENSITIVE confidentiality must route to human review."""
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778800"
    )
    await _force_question_confidentiality(db_session, q_id, confidentiality_level="SENSITIVE")

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(client, q_id, exp_headers)

    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW", (
        "SENSITIVE question must go to SUBMITTED_FOR_REVIEW"
    )
    assert ans_data["sent_at"] is None
    mock_task.delay.assert_not_called()


@pytest.mark.asyncio
async def test_highly_confidential_requires_review(
    client: AsyncClient, db_session: AsyncSession
):
    """HIGHLY_CONFIDENTIAL must route to human review."""
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778801"
    )
    await _force_question_confidentiality(
        db_session, q_id, confidentiality_level="HIGHLY_CONFIDENTIAL"
    )

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(client, q_id, exp_headers)

    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW", (
        "HIGHLY_CONFIDENTIAL question must go to SUBMITTED_FOR_REVIEW"
    )
    assert ans_data["sent_at"] is None
    mock_task.delay.assert_not_called()


@pytest.mark.asyncio
async def test_emergency_urgency_requires_review(
    client: AsyncClient, db_session: AsyncSession
):
    """EMERGENCY urgency (crisis, life-risk questions) must require human review."""
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778802"
    )
    await _force_question_confidentiality(
        db_session, q_id, confidentiality_level="NORMAL", urgency_level="EMERGENCY"
    )

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(client, q_id, exp_headers)

    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW", (
        "EMERGENCY urgency question must go to SUBMITTED_FOR_REVIEW — "
        "auto-delivery of crisis responses without human oversight is unacceptable"
    )
    assert ans_data["sent_at"] is None
    mock_task.delay.assert_not_called()

    q_detail = (
        await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)
    ).json()
    assert q_detail["status"] == "ANSWER_REVIEW"


@pytest.mark.asyncio
async def test_critical_urgency_requires_review(
    client: AsyncClient, db_session: AsyncSession
):
    """CRITICAL urgency (highest triage level) must require human review."""
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778803"
    )
    await _force_question_confidentiality(
        db_session, q_id, confidentiality_level="NORMAL", urgency_level="CRITICAL"
    )

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(client, q_id, exp_headers)

    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW", (
        "CRITICAL urgency question must go to SUBMITTED_FOR_REVIEW"
    )
    assert ans_data["sent_at"] is None
    mock_task.delay.assert_not_called()


@pytest.mark.asyncio
async def test_normal_routine_question_auto_approves(
    client: AsyncClient, db_session: AsyncSession
):
    """
    NORMAL confidentiality + ROUTINE urgency must auto-approve without review.
    Verifies the gate is not over-blocking and that the routine happy path still works.
    The Celery task is expected to be dispatched (if the sender has a Telegram ID).
    """
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778804"
    )
    await _force_question_confidentiality(
        db_session, q_id, confidentiality_level="NORMAL", urgency_level="ROUTINE"
    )

    with patch("app.worker.send_telegram_notification") as mock_task:
        ans_data = await _submit_answer(
            client, q_id, exp_headers, answer_text="ቀላል የዕለት ተዕለት ጥያቄ ምላሽ"
        )

    assert ans_data["answer_status"] == "APPROVED", (
        "NORMAL/ROUTINE question must auto-approve without requiring human review"
    )
    assert ans_data["sent_at"] is None, "sent_at must not be set before Telegram confirms delivery"
    # Celery task MUST have been dispatched for the Telegram sender
    mock_task.delay.assert_called_once()

    q_detail = (
        await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)
    ).json()
    assert q_detail["status"] == "COMPLETED", (
        "NORMAL/ROUTINE question must move to COMPLETED on auto-approval"
    )


@pytest.mark.asyncio
async def test_restricted_answer_survives_to_full_review_approval(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Full end-to-end regression for RESTRICTED questions:
    1. Expert submits → SUBMITTED_FOR_REVIEW (no auto-dispatch)
    2. Admin approves review → APPROVED, Celery dispatched once
    3. Answer is confirmed APPROVED in DB before dispatch attempt
    """
    admin_headers = await _admin_headers(client)
    q_id, _, exp_headers = await _create_expert_and_question(
        client, admin_headers, telegram_user_id="5566778805"
    )
    await _force_question_confidentiality(db_session, q_id, confidentiality_level="RESTRICTED")

    # Step 1: Expert submits — must go to review, no Celery dispatch
    with patch("app.worker.send_telegram_notification") as mock_submit:
        ans_data = await _submit_answer(client, q_id, exp_headers, "ሚስጥራዊ ምላሽ ለ RESTRICTED ጥያቄ")

    ans_id = ans_data["id"]
    assert ans_data["answer_status"] == "SUBMITTED_FOR_REVIEW"
    mock_submit.delay.assert_not_called()

    # Step 2: Admin approves the review — Celery must dispatch exactly once
    dispatched_ids: list[str] = []

    def _capture_dispatch(chat_id, message, answer_id=None):
        dispatched_ids.append(answer_id)

    with patch("app.worker.send_telegram_notification") as mock_review:
        mock_review.delay.side_effect = _capture_dispatch
        rev_res = await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ፈቅዷል"},
            headers=admin_headers,
        )

    assert rev_res.status_code == 201, f"Review approval failed: {rev_res.text}"
    assert len(dispatched_ids) == 1, (
        f"Expected exactly 1 Celery dispatch after review approval, got {len(dispatched_ids)}"
    )
    assert dispatched_ids[0] == ans_id

    # Step 3: DB must show APPROVED before any delivery
    answers = (
        await client.get(
            f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers
        )
    ).json()
    approved = next((a for a in answers if a["id"] == ans_id), None)
    assert approved is not None
    assert approved["answer_status"] == "APPROVED", (
        "Answer must be APPROVED in DB (committed) before Celery dispatch was called"
    )
    assert approved["sent_at"] is None, "sent_at must not be set until Telegram confirms delivery"
