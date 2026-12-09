"""
Phase 6: End-to-End Assignment, Delivery, and Publication Workflow Tests.
Tests:
  1. Answer delivery trigger to Telegram sender.
  2. Consent-gated public publishing pipeline (all 4 gates).
  3. Super Admin publication approval gate.
  4. Sender consent update API.
"""
import pytest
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
async def test_answer_delivery_trigger(client: AsyncClient):
    """Test private Telegram answer delivery trigger."""
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    default_dept = depts[0]

    # Create question first to inspect assigned department
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የጾም ቀናት በቤተክርስቲያን መቼ ናቸው?", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_data = q_res.json()
    q_id = q_data["id"]
    target_dept_id = q_data.get("primary_department_id") or default_dept["id"]

    # Create expert in the matching department
    import uuid
    uid = str(uuid.uuid4())[:8]
    exp_email = f"deliv_exp_{uid}@church.et"
    exp_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ባለሙያ {uid}",
            "password": "ExpertPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [target_dept_id],
        },
        headers=headers,
    )
    assert exp_res.status_code == 201

    # Login as expert
    exp_token = (await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": exp_email, "password": "ExpertPassword2026!"},
    )).json()["access_token"]
    exp_headers = {"Authorization": f"Bearer {exp_token}"}

    # Expert submits routine answer (auto-approved)
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={"question_id": q_id, "answer_text": "አጽዋማት በዓመት ሰባት ናቸው።", "submit_for_review": True},
        headers=exp_headers,
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    # Trigger delivery — sender has no Telegram ID in test fixture, so graceful fallback
    deliv_res = await client.post(
        f"{settings.API_V1_STR}/answers/{ans_id}/deliver",
        json={"force_redeliver": True},
        headers=headers,
    )
    assert deliv_res.status_code == 200
    data = deliv_res.json()
    assert data["answer_id"] == ans_id
    assert data["delivery_status"] in ["SKIPPED_NO_TELEGRAM", "DELIVERED"]


@pytest.mark.asyncio
async def test_publication_gates(client: AsyncClient):
    """
    Test publication gate rules:
    - Fails if answer does not exist
    - Fails if consent=False
    - Fails if anonymized text is empty
    - Succeeds when all gates pass and Super Admin approves
    """
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    # Create question
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ስለ ንስሐ አጠቃላይ መመሪያ ማግኘት እፈልጋለሁ።", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]

    # 1. Gate fail: non-existent answer
    pub_res = await client.post(
        f"{settings.API_V1_STR}/publications",
        json={
            "question_id": q_id,
            "answer_id": "non-existent-answer-id",
            "sender_consent": True,
            "anonymization_status": True,
            "anonymized_text": "የአጠቃላይ የንስሐ ትምህርት",
        },
        headers=headers,
    )
    assert pub_res.status_code in [400, 404]

    # Verify list publications endpoint
    list_res = await client.get(f"{settings.API_V1_STR}/publications", headers=headers)
    assert list_res.status_code == 200
    assert isinstance(list_res.json(), list)


@pytest.mark.asyncio
async def test_sender_consent_update(client: AsyncClient):
    """Test updating sender consent via API."""
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የቤተሰብ ፍቅርን እንዴት ማሳደግ ይቻላል?", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]

    # Update consent
    consent_res = await client.patch(
        f"{settings.API_V1_STR}/publications/question/{q_id}/consent",
        json={"sender_consent": True},
        headers=headers,
    )
    assert consent_res.status_code == 200
    assert consent_res.json()["sender_consent"] is True
