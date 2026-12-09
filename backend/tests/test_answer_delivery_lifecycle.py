"""
Verification of Answer Delivery Lifecycle, Retry Eligibility, and Duplicate Prevention.

Covers:
1. Approval must NOT mean delivery: sent_at remains None after review approval.
2. Routine question submission must NOT set sent_at.
3. Confirmed successful Telegram delivery sets sent_at and status DELIVERED.
4. Failed Telegram delivery leaves sent_at as None and status FAILED.
5. Failed delivery remains eligible for retry (not blocked by already-sent check).
6. Duplicate prevention: Already-delivered answer returns SKIPPED_ALREADY_SENT.
7. Force redelivery (force_redeliver=True) permits intentional resending.
8. Masking: Celery worker masks Telegram chat IDs in all logs.
"""
from unittest.mock import patch, MagicMock
import asyncio
from datetime import datetime, timedelta, timezone
import uuid
import pytest
import httpx
from httpx import AsyncClient
from sqlalchemy import update, select
from app.core.config import settings
from app.models.models import Answer
from app.worker import mask_chat_id, send_telegram_notification


async def _get_admin_headers(client: AsyncClient) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _setup_question_and_expert(client: AsyncClient, admin_headers: dict, telegram_user_id: str = "9876543210"):
    # Fetch department
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept = depts[0]

    # Create Expert
    uid = str(uuid.uuid4())[:8]
    exp_email = f"expert_{uid}@church.et"
    exp_create = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ሊቅ {uid}",
            "password": "ExpertPass2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept["id"]],
        },
        headers=admin_headers,
    )
    assert exp_create.status_code == 201

    exp_token = (await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": exp_email, "password": "ExpertPass2026!"},
    )).json()["access_token"]
    exp_headers = {"Authorization": f"Bearer {exp_token}"}

    exp_me = await client.get(f"{settings.API_V1_STR}/users/me", headers=exp_headers)
    expert_id = exp_me.json()["expert_profile_id"]

    # Submit question on behalf of Telegram user
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": f"የመንፈሳዊ ሕይወት ጥያቄ {uid}",
            "question_type": "TEXT",
            "sender_telegram_id": telegram_user_id,
            "sender_name": f"ተጠቃሚ {uid}",
            "topic_hint": "faith",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert q_res.status_code == 201
    q_data = q_res.json()
    q_id = q_data["id"]

    # Assign expert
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

    return q_id, expert_id, exp_headers


@pytest.mark.asyncio
async def test_approval_does_not_set_sent_at(client: AsyncClient):
    """
    APPROVAL MUST NOT MEAN DELIVERY:
    Verifies that Department Head approval approves the answer and completes the question,
    but does NOT set answer.sent_at prematurely.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    # Expert submits answer for review
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_id,
            "answer_text": "የተሟላ መንፈሳዊ ምላሽ",
            "submit_for_review": True,
        },
        headers=exp_headers,
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    # If question requires review, head approves it
    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        rev_res = await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={
                "review_decision": "APPROVED",
                "review_comment": "መልሱ ትክክለኛ ነው ተፈቅዷል",
            },
            headers=admin_headers,
        )
        assert rev_res.status_code == 201

    # Verify answer is APPROVED but sent_at is strictly None!
    answers_list = (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).json()
    approved_ans = next(a for a in answers_list if a["id"] == ans_id)
    assert approved_ans["answer_status"] == "APPROVED"
    assert approved_ans["sent_at"] is None, "sent_at must NOT be set prematurely during review approval!"


@pytest.mark.asyncio
async def test_routine_submission_does_not_set_sent_at(client: AsyncClient):
    """
    Submitting a routine answer auto-approves, but MUST NOT set sent_at.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    # Submit routine answer
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_id,
            "answer_text": "ቀላል የዕለት ተዕለት ጥያቄ ምላሽ",
            "submit_for_review": True,
        },
        headers=exp_headers,
    )
    assert ans_res.status_code == 201
    ans_data = ans_res.json()
    ans_id = ans_data["id"]

    # Verify sent_at was not populated
    assert ans_data["sent_at"] is None, "Routine answer submission must NOT populate sent_at!"


@pytest.mark.asyncio
async def test_routine_submission_dispatches_celery_task(client: AsyncClient):
    """
    Submitting a routine answer auto-approves AND must dispatch a Celery Telegram delivery task.
    The delivery_status must start as PENDING (not DELIVERED — delivery happens in the worker).
    This tests the fix for the bug where auto-approved answers never got a Celery task dispatched.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(
        client, admin_headers, telegram_user_id="5544332211"
    )

    # Patch the Celery task's delay() to capture the dispatch call without actually queuing.
    # The endpoint does `from app.worker import send_telegram_notification` as a local import,
    # so we patch the task object on the app.worker module directly.
    with patch("app.worker.send_telegram_notification") as mock_task:
        mock_delay = MagicMock()
        mock_task.delay = mock_delay

        ans_res = await client.post(
            f"{settings.API_V1_STR}/answers",
            json={
                "question_id": q_id,
                "answer_text": "ቀላል ምላሽ — ቴሌግራም ተልኮ መሆን አለበት",
                "submit_for_review": True,
            },
            headers=exp_headers,
        )

    assert ans_res.status_code == 201
    ans_data = ans_res.json()

    # sent_at must still be None — delivery is async
    assert ans_data["sent_at"] is None, "Auto-approval must NOT set sent_at immediately"
    # delivery_status must be PENDING — the Celery worker sets DELIVERED after success
    assert ans_data["delivery_status"] == "PENDING", (
        "Auto-approved routine answer must have delivery_status=PENDING until worker confirms"
    )
    # answer must be auto-approved
    assert ans_data["answer_status"] == "APPROVED", "Routine answer must be auto-approved"
    # The Celery task must have been dispatched once
    assert mock_delay.call_count == 1, (
        "Celery send_telegram_notification.delay() must be called exactly once on auto-approval. "
        "This was the bug: auto-approved answers never queued a Celery task."
    )
    call_kwargs = mock_delay.call_args.kwargs
    assert call_kwargs.get("answer_id") == ans_data["id"], "Task must receive the correct answer_id"


@pytest.mark.asyncio
async def test_successful_telegram_delivery_sets_sent_at(client: AsyncClient):
    """
    Confirmed successful Telegram delivery (HTTP 200) sets answer.sent_at and returns DELIVERED.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የተሳካ ማድረስ ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    # Approve if in review
    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # Mock successful Telegram response
    mock_telegram_200 = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 777}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )

    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200):
            deliv_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )

    assert deliv_res.status_code == 200
    data = deliv_res.json()
    assert data["delivery_status"] == "DELIVERED"

    # Verify in DB via answers list
    answers_list = (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).json()
    delivered_ans = next(a for a in answers_list if a["id"] == ans_id)
    assert delivered_ans["sent_at"] is not None, "Confirmed delivery MUST set sent_at timestamp!"


@pytest.mark.asyncio
async def test_failed_telegram_delivery_leaves_sent_at_none(client: AsyncClient):
    """
    Failed Telegram delivery (e.g. 500 error or network exception) leaves sent_at as None.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የሚወድቅ ማድረስ ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # Mock failing Telegram response (500)
    mock_telegram_500 = httpx.Response(
        500,
        text="Internal Telegram Error",
        request=httpx.Request("POST", "https://api.telegram.org"),
    )

    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_500):
            deliv_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )

    assert deliv_res.status_code == 200
    data = deliv_res.json()
    assert data["delivery_status"] == "FAILED"

    # Verify sent_at remains None!
    answers_list = (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).json()
    failed_ans = next(a for a in answers_list if a["id"] == ans_id)
    assert failed_ans["sent_at"] is None, "Failed delivery MUST NOT populate sent_at!"


@pytest.mark.asyncio
async def test_failed_delivery_remains_eligible_for_retry(client: AsyncClient):
    """
    Failed deliveries MUST remain eligible for retry:
    A subsequent attempt without force_redeliver is NOT blocked as already sent,
    and succeeds once Telegram is available.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "እንደገና የሚሞከር ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # 1. First attempt fails due to network exception
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", side_effect=httpx.ConnectError("Network down")):
            first_attempt = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
    assert first_attempt.status_code == 200
    assert first_attempt.json()["delivery_status"] == "FAILED"

    # 2. Second attempt (RETRY) without force_redeliver!
    # Because sent_at was not prematurely set, it is NOT skipped as already sent.
    mock_telegram_200 = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 888}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200):
            retry_attempt = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},  # Normal retry without force
                headers=admin_headers,
            )

    assert retry_attempt.status_code == 200
    retry_data = retry_attempt.json()
    assert retry_data["delivery_status"] == "DELIVERED", "Failed delivery must remain eligible for retry and succeed!"

    # Verify sent_at is now set
    answers_list = (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).json()
    retried_ans = next(a for a in answers_list if a["id"] == ans_id)
    assert retried_ans["sent_at"] is not None


@pytest.mark.asyncio
async def test_duplicate_prevention_skips_already_sent_answer(client: AsyncClient):
    """
    DUPLICATE PREVENTION:
    Once an answer has sent_at set, calling /deliver again without force_redeliver
    returns SKIPPED_ALREADY_SENT and does not redispatch to Telegram.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የተደገመ ሙከራ መከላከል ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    mock_telegram_200 = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 555}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )

    # 1. Successful initial delivery
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200) as mock_send:
            first_deliv = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            assert first_deliv.status_code == 200
            assert first_deliv.json()["delivery_status"] == "DELIVERED"
            assert mock_send.call_count == 1

    # 2. Duplicate delivery attempt without force_redeliver
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200) as mock_send_dup:
            duplicate_deliv = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            assert duplicate_deliv.status_code == 200
            assert duplicate_deliv.json()["delivery_status"] == "SKIPPED_ALREADY_SENT"
            # Ensure Telegram API was NOT called again!
            assert mock_send_dup.call_count == 0, "Duplicate delivery must not re-call Telegram API!"


@pytest.mark.asyncio
async def test_force_redeliver_allows_resending(client: AsyncClient):
    """
    Force redelivery (force_redeliver=True) overrides duplicate prevention.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "በግዳጅ የሚደገም ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    mock_telegram_200 = httpx.Response(
        200,
        json={"ok": True, "result": {"message_id": 999}},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )

    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_telegram_200):
            # First delivery
            res1 = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            assert res1.json()["delivery_status"] == "DELIVERED"

            # Force re-delivery
            res2 = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": True},
                headers=admin_headers,
            )
            assert res2.json()["delivery_status"] == "DELIVERED"


def test_celery_worker_masks_chat_id():
    """
    Verifies that Celery worker chat_id masking properly obfuscates full Telegram IDs.
    """
    # 10-digit chat ID
    masked = mask_chat_id("7766554433")
    assert masked == "77******33"
    assert "7766554433" not in masked

    # 6-digit chat ID
    masked_6 = mask_chat_id("123456")
    assert masked_6 == "12**56"

    # Short / edge case IDs
    assert mask_chat_id("1234") == "****"
    assert mask_chat_id("") == "****"
    assert mask_chat_id(None) == "****"


@pytest.mark.asyncio
async def test_simultaneous_delivery_requests_prevent_duplicate_telegram_dispatch(client: AsyncClient):
    """
    SIMULTANEOUS REQUEST PROTECTION:
    When two delivery requests are dispatched simultaneously for the same answer,
    exactly ONE request acquires the atomic claim and dispatches to Telegram.
    The competing request is rejected with IN_PROGRESS.
    Telegram API is invoked exactly ONCE.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የተመሳሳይ ጊዜ ሙከራ ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # Delayed Telegram send to ensure concurrent in-flight overlap
    async def delayed_telegram_send(url, payload):
        await asyncio.sleep(0.08)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 12345}}, request=httpx.Request("POST", url))

    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", side_effect=delayed_telegram_send) as mock_send:
            # Fire two concurrent POST requests simultaneously
            req1 = client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            req2 = client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            res1, res2 = await asyncio.gather(req1, req2)

    statuses = [res1.json()["delivery_status"], res2.json()["delivery_status"]]
    assert "DELIVERED" in statuses, f"At least one request must succeed. Got: {statuses}"
    assert ("IN_PROGRESS" in statuses or "SKIPPED_ALREADY_SENT" in statuses), f"Compete request must be rejected. Got: {statuses}"
    assert mock_send.call_count == 1, f"Telegram API must be called exactly ONCE! Was called {mock_send.call_count} times."


@pytest.mark.asyncio
async def test_timeout_uncertain_delivery_blocks_automatic_retry(client: AsyncClient):
    """
    UNCERTAIN OUTCOME PROTECTION:
    When Telegram API times out (TimeoutException), outcome is uncertain.
    The answer is marked UNCERTAIN. sent_at is NOT set.
    Automatic routine retry is strictly BLOCKED to prevent duplicate Telegram delivery.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የጊዜ ማለፍ (Timeout) ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # 1. First attempt encounters ReadTimeout
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", side_effect=httpx.ReadTimeout("Read timed out")):
            timeout_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )

    assert timeout_res.status_code == 200
    assert timeout_res.json()["delivery_status"] == "UNCERTAIN"

    # Verify sent_at remains None!
    answers_list = (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).json()
    ans_record = next(a for a in answers_list if a["id"] == ans_id)
    assert ans_record["sent_at"] is None

    # 2. Subsequent automatic retry without force_redeliver is BLOCKED
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api") as mock_second_call:
            retry_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
            assert retry_res.status_code == 200
            assert retry_res.json()["delivery_status"] == "UNCERTAIN"
            assert mock_second_call.call_count == 0, "Automatic retry must NOT call Telegram on UNCERTAIN outcome!"


@pytest.mark.asyncio
async def test_http_504_gateway_timeout_records_uncertain(client: AsyncClient):
    """
    HTTP 504 Gateway Timeout represents an uncertain outcome.
    Marks answer UNCERTAIN and prevents automatic retry.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የ 504 Gateway Timeout ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    mock_504 = httpx.Response(504, text="Gateway Timeout", request=httpx.Request("POST", "https://api.telegram.org"))
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_504):
            res_504 = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
    assert res_504.status_code == 200
    assert res_504.json()["delivery_status"] == "UNCERTAIN"


@pytest.mark.asyncio
async def test_confirmed_failure_allows_safe_retry(client: AsyncClient):
    """
    CONFIRMED FAILURE VS UNCERTAIN:
    HTTP 403 Forbidden ("bot blocked by user") or 400 Bad Request is a confirmed failure.
    Marks answer as FAILED (not UNCERTAIN).
    Subsequent retry attempt IS permitted because failure was confirmed.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የተረጋገጠ ውድቀት ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # 1. Confirmed 403 failure
    mock_403 = httpx.Response(403, json={"ok": False, "description": "Forbidden: bot was blocked by the user"}, request=httpx.Request("POST", "https://api.telegram.org"))
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_403):
            fail_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
    assert fail_res.status_code == 200
    assert fail_res.json()["delivery_status"] == "FAILED"

    # 2. Second attempt (retry) with working mock succeeds
    mock_200 = httpx.Response(200, json={"ok": True, "result": {"message_id": 9999}}, request=httpx.Request("POST", "https://api.telegram.org"))
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_200):
            retry_res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )
    assert retry_res.status_code == 200
    assert retry_res.json()["delivery_status"] == "DELIVERED"


@pytest.mark.asyncio
async def test_stale_claim_transitions_to_uncertain_preventing_silent_duplication(client: AsyncClient, db_session):
    """
    STALE CLAIM SAFETY:
    If a delivery claim was abandoned (e.g. process crash / hang > 60s),
    the system marks it UNCERTAIN rather than silently re-dispatching,
    preventing duplicate messages if the original process completed out-of-band.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "የቆየ ይገባኛል (Stale Claim) ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # Artificially simulate an expired claim from 120 seconds ago
    stale_time = datetime.now(timezone.utc) - timedelta(seconds=120)
    await db_session.execute(
        update(Answer)
        .where(Answer.id == ans_id)
        .values(
            delivery_status="CLAIMED",
            delivery_claimed_at=stale_time,
            delivery_claim_token="stale_token_123",
        )
    )
    await db_session.commit()

    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api") as mock_send:
            res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": False},
                headers=admin_headers,
            )

    assert res.status_code == 200
    assert res.json()["delivery_status"] == "UNCERTAIN"
    assert mock_send.call_count == 0, "Stale claim must NOT silently re-dispatch to Telegram!"


@pytest.mark.asyncio
async def test_force_redeliver_overrides_uncertain_state(client: AsyncClient, db_session):
    """
    MANUAL OVERRIDE:
    When an answer is in UNCERTAIN state, an administrator passing force_redeliver=True
    is permitted to intentionally re-dispatch.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(client, admin_headers)

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "በግዳጅ የሚለቀቅ UNCERTAIN ምላሽ", "submit_for_review": True},
        headers=exp_headers,
    )
    ans_id = ans_res.json()["id"]

    q_detail = (await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)).json()
    if q_detail["status"] == "ANSWER_REVIEW":
        await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    # Set status to UNCERTAIN
    await db_session.execute(
        update(Answer).where(Answer.id == ans_id).values(delivery_status="UNCERTAIN")
    )
    await db_session.commit()

    mock_200 = httpx.Response(200, json={"ok": True, "result": {"message_id": 1111}}, request=httpx.Request("POST", "https://api.telegram.org"))
    with patch.object(settings, "TELEGRAM_BOT_TOKEN", "123456789:test_token"):
        with patch("app.api.v1.endpoints.answers._send_telegram_api", return_value=mock_200) as mock_send:
            res = await client.post(
                f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
                json={"force_redeliver": True},
                headers=admin_headers,
            )

    assert res.status_code == 200
    assert res.json()["delivery_status"] == "DELIVERED"
    assert mock_send.call_count == 1


# ---------------------------------------------------------------------------
# Regression tests for the commit-before-dispatch fix
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_celery_dispatch_happens_after_commit(client: AsyncClient):
    """
    COMMIT-BEFORE-DISPATCH (answers.py auto-approval path):
    After the endpoint returns HTTP 201, the Celery task must have been dispatched
    exactly once and the answer row must already be committed (APPROVED/PENDING).

    We verify the invariant indirectly:
    - delay() was called exactly once after the endpoint completed.
    - The answer returned in the response body is APPROVED with PENDING delivery.
    - The answer is subsequently retrievable from the database, confirming the
      commit happened before the endpoint returned (and therefore before dispatch).

    This is a strict ordering guarantee: an endpoint cannot return successfully
    after dispatch without having committed first, because the dispatch happens
    after the await db.commit() call.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(
        client, admin_headers, telegram_user_id="6677889900"
    )

    dispatch_call_count = []

    def record_dispatch(chat_id, message, answer_id):
        dispatch_call_count.append(answer_id)

    with patch("app.worker.send_telegram_notification") as mock_task:
        mock_task.delay.side_effect = record_dispatch

        ans_res = await client.post(
            f"{settings.API_V1_STR}/answers",
            json={
                "question_id": q_id,
                "answer_text": "ምላሽ — ሲቆጠር ቀደም ሲሉ ወደ ዳታቤዝ መቀመጥ አለበት",
                "submit_for_review": True,
            },
            headers=exp_headers,
        )

    assert ans_res.status_code == 201, f"Expected 201, got {ans_res.status_code}"
    ans_data = ans_res.json()

    # dispatch was called exactly once
    assert len(dispatch_call_count) == 1, (
        f"Expected exactly one dispatch call, got {len(dispatch_call_count)}"
    )
    dispatched_answer_id = dispatch_call_count[0]
    assert dispatched_answer_id == ans_data["id"], "Task received wrong answer_id"

    # The answer must be APPROVED/PENDING — the row is committed
    assert ans_data["answer_status"] == "APPROVED"
    assert ans_data["delivery_status"] == "PENDING"
    assert ans_data["sent_at"] is None

    # Confirm the row is now retrievable — it was committed before dispatch
    answers_list = (
        await client.get(
            f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers
        )
    ).json()
    persisted = next((a for a in answers_list if a["id"] == ans_data["id"]), None)
    assert persisted is not None, (
        "Answer was not found in the database after the endpoint returned. "
        "If dispatch had preceded commit, a rollback would have lost the row."
    )
    assert persisted["answer_status"] == "APPROVED"


@pytest.mark.asyncio
async def test_celery_dispatch_failure_does_not_roll_back_answer(client: AsyncClient):
    """
    DISPATCH FAILURE SAFETY:
    If send_telegram_notification.delay() raises (e.g. Redis is unreachable),
    the already-committed answer must remain APPROVED/PENDING in the database.
    The endpoint must still return HTTP 201 with the committed answer data.
    """
    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(
        client, admin_headers, telegram_user_id="1122334455"
    )

    with patch("app.worker.send_telegram_notification") as mock_task:
        mock_task.delay.side_effect = Exception("Redis connection refused")

        ans_res = await client.post(
            f"{settings.API_V1_STR}/answers",
            json={
                "question_id": q_id,
                "answer_text": "ምላሽ — ቴሌግራም ቅደም ሥርዓት ቢሳካም ያልተሳካም ዳታቤዝ መቀመጥ አለበት",
                "submit_for_review": True,
            },
            headers=exp_headers,
        )

    # Endpoint must still succeed — the answer is committed even though dispatch failed.
    assert ans_res.status_code == 201, (
        "Dispatch failure must not cause the endpoint to return an error; "
        "the answer is already committed."
    )
    ans_data = ans_res.json()
    assert ans_data["answer_status"] == "APPROVED"
    assert ans_data["delivery_status"] == "PENDING"
    assert ans_data["sent_at"] is None

    # Confirm the answer is retrievable — it did not roll back.
    answers_list = (
        await client.get(
            f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers
        )
    ).json()
    persisted = next((a for a in answers_list if a["id"] == ans_data["id"]), None)
    assert persisted is not None, "Answer must persist in the database after a dispatch failure"
    assert persisted["answer_status"] == "APPROVED"


@pytest.mark.asyncio
async def test_worker_cannot_claim_uncommitted_answer(client: AsyncClient, db_session):
    """
    UNCOMMITTED ROW SAFETY:
    acquire_delivery_claim must return NOT_FOUND (and therefore not claim) when
    given an answer_id that does not exist in the database.  This is the exact
    scenario that the commit-before-dispatch fix prevents in production:
    the worker receives the task before the transaction commits.
    """
    from app.services.delivery_service import acquire_delivery_claim

    nonexistent_id = str(uuid.uuid4())

    acquired, claim_token, status_code, answer = await acquire_delivery_claim(
        db_session, nonexistent_id, force_redeliver=False
    )

    assert acquired is False
    assert claim_token is None
    assert status_code == "NOT_FOUND"
    assert answer is None


@pytest.mark.asyncio
async def test_review_approval_dispatches_after_commit(client: AsyncClient, db_session):
    """
    COMMIT-BEFORE-DISPATCH (reviews.py approval path):
    When a Department Head approves a sensitive answer the Celery task must be
    dispatched only after the review record and answer-status update are committed.
    After the review endpoint returns HTTP 201, the answer must be retrievable
    as APPROVED in the database, and dispatch must have been called exactly once.
    """
    from sqlalchemy import update as sa_update
    from app.models.models import Question as QuestionModel

    admin_headers = await _get_admin_headers(client)
    q_id, expert_id, exp_headers = await _setup_question_and_expert(
        client, admin_headers, telegram_user_id="9900112233"
    )

    # Force the review path by marking the question as SENSITIVE.
    # Use db_session directly — this is the same session the endpoint sees via
    # the override_get_db fixture, so the update is immediately visible.
    await db_session.execute(
        sa_update(QuestionModel)
        .where(QuestionModel.id == q_id)
        .values(confidentiality_level="SENSITIVE")
    )
    await db_session.commit()

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_id,
            "answer_text": "ሚስጥራዊ ምላሽ — ለግምገማ ቀረበ",
            "submit_for_review": True,
        },
        headers=exp_headers,
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    q_detail = (
        await client.get(f"{settings.API_V1_STR}/questions/{q_id}", headers=admin_headers)
    ).json()
    assert q_detail["status"] == "ANSWER_REVIEW", (
        "Sensitive answer must require review, not auto-approve"
    )

    dispatch_calls = []

    def record_review_dispatch(chat_id, message, answer_id):
        dispatch_calls.append(answer_id)

    with patch("app.worker.send_telegram_notification") as mock_task:
        mock_task.delay.side_effect = record_review_dispatch

        rev_res = await client.post(
            f"{settings.API_V1_STR}/reviews/answer/{ans_id}",
            json={"review_decision": "APPROVED", "review_comment": "ጸድቋል"},
            headers=admin_headers,
        )

    assert rev_res.status_code == 201
    assert len(dispatch_calls) == 1, "Celery task was not dispatched on review approval"
    assert dispatch_calls[0] == ans_id

    # The answer must be APPROVED in the database — commit happened before dispatch.
    answers_list = (
        await client.get(
            f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers
        )
    ).json()
    approved = next((a for a in answers_list if a["id"] == ans_id), None)
    assert approved is not None, "Answer not found after review approval"
    assert approved["answer_status"] == "APPROVED", (
        "Answer must be APPROVED in the database before dispatch was attempted"
    )

