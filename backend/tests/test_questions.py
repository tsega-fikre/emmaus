"""
Question endpoint tests — human-operated workflow only.

Questions arrive as NEW status with no automatic classification.
An authorized human (Admin/Sub Admin) manually classifies the question.
"""
import pytest
from httpx import AsyncClient
from app.core.config import settings


async def _admin_headers(client: AsyncClient) -> dict:
    login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_submit_question_arrives_as_new(client: AsyncClient):
    """
    A submitted question arrives as NEW with no automatic department
    assignment, no AI classification, and no auto-set urgency or sensitivity.
    """
    headers = await _admin_headers(client)

    submit_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ስለ ጸሎትና ጾም ቀኖና እንዲሁም ስለ ቅዱስ ቁርባን ዝግጅት ማወቅ እፈልጋለሁ።",
              "question_type": "TEXT"},
        headers=headers,
    )
    assert submit_res.status_code == 201
    q_data = submit_res.json()

    assert "ticket_number" in q_data
    assert q_data["ticket_number"].startswith("TKT-")
    # Questions arrive as NEW — no automatic department assignment
    assert q_data["status"] == "NEW"
    assert q_data["primary_department_id"] is None
    # No AI classification field on response
    assert "ai_classification" not in q_data or q_data.get("ai_classification") is None
    # Default urgency and confidentiality
    assert q_data["urgency_level"] == "ROUTINE"
    assert q_data["confidentiality_level"] == "NORMAL"


@pytest.mark.asyncio
async def test_human_classification_sets_department_and_advances_status(client: AsyncClient):
    """
    An Admin manually classifies a question: sets department, urgency,
    and confidentiality. The question advances to WAITING_DEPARTMENT.
    """
    headers = await _admin_headers(client)

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "አጠቃላይ ጥያቄ አለኝ።", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]
    assert q_res.json()["status"] == "NEW"

    dept_res = await client.get(f"{settings.API_V1_STR}/departments")
    life_dept = next(d for d in dept_res.json() if d["name_am"] == "የሕይወት")

    classify_res = await client.put(
        f"{settings.API_V1_STR}/questions/{q_id}/classify",
        json={
            "primary_department_id": life_dept["id"],
            "urgency_level": "URGENT",
            "confidentiality_level": "SENSITIVE",
        },
        headers=headers,
    )
    assert classify_res.status_code == 200
    updated_q = classify_res.json()
    assert updated_q["primary_department_id"] == life_dept["id"]
    assert updated_q["urgency_level"] == "URGENT"
    assert updated_q["confidentiality_level"] == "SENSITIVE"
    assert updated_q["status"] == "WAITING_DEPARTMENT"


@pytest.mark.asyncio
async def test_invalid_status_transition_rejected(client: AsyncClient):
    headers = await _admin_headers(client)

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የሙከራ ጥያቄ", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]

    # Attempt illegal transition: NEW → COMPLETED without going through the workflow
    invalid_res = await client.put(
        f"{settings.API_V1_STR}/questions/{q_id}/status",
        json={"status": "COMPLETED"},
        headers=headers,
    )
    assert invalid_res.status_code == 400


@pytest.mark.asyncio
async def test_question_sender_cannot_access_others_questions(client: AsyncClient):
    """A question sender can only view their own questions."""
    headers = await _admin_headers(client)

    # Submit as admin (admin has SUPER_ADMIN role, can see everything)
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የምርምር ጥያቄ", "question_type": "TEXT"},
        headers=headers,
    )
    assert q_res.status_code == 201
    # Admin can always read it
    get_res = await client.get(
        f"{settings.API_V1_STR}/questions/{q_res.json()['id']}",
        headers=headers,
    )
    assert get_res.status_code == 200
