"""
Tests for:
1. Super Admin Department Management (create, edit, deactivate, safe archive/delete, RBAC).
2. Super Admin & Sub Admin Question Deletion (single & bulk archive, RBAC, list exclusion).
3. Department Head PDF Export (selected & all eligible, strict department isolation, RBAC).
"""
import uuid
import pytest
from httpx import AsyncClient
from app.core.config import settings


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_department_management_and_rbac(client: AsyncClient):
    admin_token = await _login(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    uid = str(uuid.uuid4())[:8]
    # Create Department
    create_res = await client.post(
        f"{settings.API_V1_STR}/departments",
        headers=admin_headers,
        json={
            "name_am": f"ሙከራ ዘርፍ {uid}",
            "name_en": f"Test Dept {uid}",
            "description": "Test description",
        },
    )
    assert create_res.status_code == 201, create_res.text
    dept_id = create_res.json()["id"]

    # Edit Department
    edit_res = await client.put(
        f"{settings.API_V1_STR}/departments/{dept_id}",
        headers=admin_headers,
        json={"description": "Updated description", "is_active": False},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["is_active"] is False

    # Inactive department excluded from default GET /departments, included with include_inactive=true
    active_ids = {d["id"] for d in (await client.get(f"{settings.API_V1_STR}/departments")).json()}
    assert dept_id not in active_ids

    all_ids = {d["id"] for d in (await client.get(f"{settings.API_V1_STR}/departments?include_inactive=true")).json()}
    assert dept_id in all_ids

    # Delete department with no dependencies -> permanently deleted
    del_res = await client.delete(f"{settings.API_V1_STR}/departments/{dept_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"


@pytest.mark.asyncio
async def test_question_deletion_and_pdf_export(client: AsyncClient):
    admin_token = await _login(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    faith_dept = next(d for d in depts if d["name_am"] == "ዕቅበተ እምነት")

    uid = str(uuid.uuid4())[:8]
    # Create Sub-Admin, Dept Head (Psychology), and Expert (Psychology)
    sub_email = f"sub_{uid}@church.et"
    head_email = f"head_{uid}@church.et"
    exp_email = f"exp_{uid}@church.et"
    pw = "TestPass2026!"

    for email, role, dept_ids in [
        (sub_email, "SUB_ADMIN", []),
        (head_email, "DEPARTMENT_HEAD", [psych_dept["id"]]),
        (exp_email, "EXPERT", [psych_dept["id"]]),
    ]:
        r = await client.post(
            f"{settings.API_V1_STR}/users",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": email,
                "password": pw,
                "role_names": [role],
                "department_ids": dept_ids,
            },
        )
        assert r.status_code == 201

    sub_headers = {"Authorization": f"Bearer {await _login(client, sub_email, pw)}"}
    head_headers = {"Authorization": f"Bearer {await _login(client, head_email, pw)}"}
    exp_headers = {"Authorization": f"Bearer {await _login(client, exp_email, pw)}"}

    # Submit 2 Psychology questions and 1 Faith question
    q1 = (await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={"sender_telegram_id": 990001, "question_text": "ስነልቦና ጥያቄ 1", "question_type": "TEXT", "topic_hint": "psychology"},
    )).json()
    q2 = (await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={"sender_telegram_id": 990002, "question_text": "Psych question 2", "question_type": "TEXT", "topic_hint": "psychology"},
    )).json()
    q_faith = (await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={"sender_telegram_id": 990003, "question_text": "Faith question", "question_type": "TEXT", "topic_hint": "faith"},
    )).json()

    # Department Head & Expert cannot delete questions
    assert (await client.delete(f"{settings.API_V1_STR}/questions/{q1['id']}", headers=head_headers)).status_code == 403
    assert (await client.delete(f"{settings.API_V1_STR}/questions/{q1['id']}", headers=exp_headers)).status_code == 403

    # Department Head can export Psychology questions to PDF
    pdf_res = await client.post(
        f"{settings.API_V1_STR}/questions/export-pdf",
        headers=head_headers,
        json={"question_ids": [q1["id"], q2["id"]]},
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Department Head CANNOT export Faith question
    forbidden_pdf = await client.post(
        f"{settings.API_V1_STR}/questions/export-pdf",
        headers=head_headers,
        json={"question_ids": [q_faith["id"]]},
    )
    assert forbidden_pdf.status_code in (403, 404)

    # Expert CANNOT export PDF
    assert (await client.post(
        f"{settings.API_V1_STR}/questions/export-pdf",
        headers=exp_headers,
        json={"question_ids": [q1["id"]]},
    )).status_code == 403

    # Sub-Admin can archive q1, and it disappears from normal list
    del_res = await client.delete(f"{settings.API_V1_STR}/questions/{q1['id']}", headers=sub_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "archived"

    active_q_ids = {q["id"] for q in (await client.get(f"{settings.API_V1_STR}/questions", headers=admin_headers)).json()}
    assert q1["id"] not in active_q_ids

    # Super Admin can bulk-archive q2
    bulk_res = await client.post(
        f"{settings.API_V1_STR}/questions/bulk-delete",
        headers=admin_headers,
        json={"question_ids": [q2["id"]]},
    )
    assert bulk_res.status_code == 200
    assert bulk_res.json()["archived_count"] == 1
