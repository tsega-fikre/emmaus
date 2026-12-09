"""
Tests for mandatory Telegram department selection, deterministic tag-based
assignment, strict department-head isolation, expert assignment visibility,
and Admin/Sub-Admin permissions.
"""
import uuid
import pytest
from httpx import AsyncClient
from app.core.config import settings


async def _get_admin_token(client: AsyncClient) -> str:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert res.status_code == 200
    return res.json()["access_token"]


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tag,expected_dept_name",
    [
        ("psychology", "Psychology"),
        ("faith", "ዕቅበተ እምነት"),
        ("life", "የሕይወት"),
    ],
)
async def test_telegram_department_tag_assignment(client: AsyncClient, tag: str, expected_dept_name: str):
    """Selecting each of the 3 department tags assigns the exact corresponding department."""
    res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={
            "sender_telegram_id": 880000111,
            "question_text": f"Test question for {expected_dept_name}",
            "question_type": "TEXT",
            "topic_hint": tag,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["primary_department_id"] is not None
    assert data["primary_department_name"] == expected_dept_name


@pytest.mark.asyncio
async def test_telegram_submission_without_department_rejected(client: AsyncClient):
    """Submitting a Telegram question without selecting a department is rejected with 400."""
    res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={
            "sender_telegram_id": 880000112,
            "question_text": "Question without department",
            "question_type": "TEXT",
        },
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_department_isolation_and_manual_expert_assignment(client: AsyncClient):
    """
    Verify:
    - Department Head sees only their own department's questions (list & detail).
    - Department Head cannot access another department's question by ID (403).
    - Expert cannot access unassigned questions (list & detail).
    - Department Head can manually assign an expert, after which the expert can access it.
    - Admin/Sub-Admin can view questions across departments.
    """
    admin_token = await _get_admin_token(client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    depts_res = await client.get(f"{settings.API_V1_STR}/departments")
    assert depts_res.status_code == 200
    depts = depts_res.json()
    assert len(depts) == 3

    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    faith_dept = next(d for d in depts if d["name_am"] == "ዕቅበተ እምነት")

    uid = str(uuid.uuid4())[:8]
    # Create Psychology Department Head
    head_email = f"psych_head_{uid}@church.et"
    head_pw = "HeadPass2026!"
    r = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=admin_headers,
        json={
            "email": head_email,
            "full_name": f"Psych Head {uid}",
            "password": head_pw,
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [psych_dept["id"]],
        },
    )
    assert r.status_code == 201

    # Create Psychology Expert
    expert_email = f"psych_exp_{uid}@church.et"
    expert_pw = "ExpertPass2026!"
    exp_res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=admin_headers,
        json={
            "email": expert_email,
            "full_name": f"Psych Expert {uid}",
            "password": expert_pw,
            "role_names": ["EXPERT"],
            "department_ids": [psych_dept["id"]],
        },
    )
    assert exp_res.status_code == 201
    exp_user_id = exp_res.json()["id"]
    experts_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)).json()
    expert_id = next(e["id"] for e in experts_list if e["user_id"] == exp_user_id)

    # Submit one Psychology question and one Faith question via Telegram
    q_psych = (
        await client.post(
            f"{settings.API_V1_STR}/questions/telegram",
            headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
            json={
                "sender_telegram_id": 880000221,
                "question_text": "Psychology question",
                "question_type": "TEXT",
                "topic_hint": "psychology",
            },
        )
    ).json()

    q_faith = (
        await client.post(
            f"{settings.API_V1_STR}/questions/telegram",
            headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
            json={
                "sender_telegram_id": 880000222,
                "question_text": "Faith question",
                "question_type": "TEXT",
                "topic_hint": "faith",
            },
        )
    ).json()

    head_headers = {"Authorization": f"Bearer {await _login(client, head_email, head_pw)}"}
    expert_headers = {"Authorization": f"Bearer {await _login(client, expert_email, expert_pw)}"}

    # Department Head sees Psychology question, NOT Faith question
    head_list = (await client.get(f"{settings.API_V1_STR}/questions", headers=head_headers)).json()
    head_ids = {q["id"] for q in head_list}
    assert q_psych["id"] in head_ids
    assert q_faith["id"] not in head_ids

    # Department Head cannot access Faith question by ID
    forbidden_res = await client.get(f"{settings.API_V1_STR}/questions/{q_faith['id']}", headers=head_headers)
    assert forbidden_res.status_code == 403

    # Expert cannot access unassigned Psychology question
    exp_list_before = (await client.get(f"{settings.API_V1_STR}/questions", headers=expert_headers)).json()
    assert q_psych["id"] not in {q["id"] for q in exp_list_before}
    exp_detail_before = await client.get(f"{settings.API_V1_STR}/questions/{q_psych['id']}", headers=expert_headers)
    assert exp_detail_before.status_code == 403

    # Department Head manually assigns Expert to Psychology question
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        headers=head_headers,
        json={"question_id": q_psych["id"], "expert_id": expert_id},
    )
    assert assign_res.status_code == 201, assign_res.text

    # Expert can now access the assigned question
    exp_list_after = (await client.get(f"{settings.API_V1_STR}/questions", headers=expert_headers)).json()
    assert q_psych["id"] in {q["id"] for q in exp_list_after}
    exp_detail_after = await client.get(f"{settings.API_V1_STR}/questions/{q_psych['id']}", headers=expert_headers)
    assert exp_detail_after.status_code == 200

    # Admin can see both questions
    admin_list = (await client.get(f"{settings.API_V1_STR}/questions", headers=admin_headers)).json()
    admin_ids = {q["id"] for q in admin_list}
    assert q_psych["id"] in admin_ids
    assert q_faith["id"] in admin_ids
