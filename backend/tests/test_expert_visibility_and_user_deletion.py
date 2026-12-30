"""
Tests for strict department-level expert visibility and Super Admin user deletion.
"""
import uuid
import pytest
from httpx import AsyncClient
from app.core.config import settings


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _admin_headers(client: AsyncClient) -> dict:
    return await _login(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)


async def _create_user_with_role(
    client: AsyncClient,
    admin_headers: dict,
    role_name: str,
    department_ids: list[str] | None = None,
    password: str = "StrongPass2026!",
) -> tuple[dict, dict]:
    uid = str(uuid.uuid4())[:8]
    email = f"{role_name.lower()}_{uid}@church.et"
    res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": f"{role_name} {uid}",
            "password": password,
            "role_names": [role_name],
            "department_ids": department_ids or [],
        },
    )
    assert res.status_code == 201, res.text
    user_data = res.json()
    headers = await _login(client, email, password)
    return user_data, headers


async def _get_expert_profile_id(client: AsyncClient, admin_headers: dict, user_id: str) -> str:
    res = await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)
    assert res.status_code == 200
    for exp in res.json():
        if exp["user_id"] == user_id:
            return exp["id"]
    raise AssertionError(f"Expert profile not found for user_id={user_id}")


@pytest.mark.asyncio
async def test_strict_department_expert_visibility_matrix(client: AsyncClient):
    """Verify the full visibility matrix for Psychology, Life, All Departments, and Super Admin."""
    admin_headers = await _admin_headers(client)

    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")

    _, psych_head_headers = await _create_user_with_role(
        client, admin_headers, "DEPARTMENT_HEAD", [psych_dept["id"]]
    )
    _, life_head_headers = await _create_user_with_role(
        client, admin_headers, "DEPARTMENT_HEAD", [life_dept["id"]]
    )

    psych_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [psych_dept["id"]]
    )
    life_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [life_dept["id"]]
    )
    all_dept_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", []  # All Departments (department_id=None)
    )

    psych_exp_id = await _get_expert_profile_id(client, admin_headers, psych_exp_user["id"])
    life_exp_id = await _get_expert_profile_id(client, admin_headers, life_exp_user["id"])
    all_dept_exp_id = await _get_expert_profile_id(client, admin_headers, all_dept_exp_user["id"])

    # 1. Psychology Head lists experts -> sees Psychology + All Departments, NEVER Life
    psych_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=psych_head_headers)).json()
    psych_list_ids = {e["id"] for e in psych_list}
    assert psych_exp_id in psych_list_ids
    assert all_dept_exp_id in psych_list_ids
    assert life_exp_id not in psych_list_ids

    # 2. Life Head lists experts -> sees Life + All Departments, NEVER Psychology
    life_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=life_head_headers)).json()
    life_list_ids = {e["id"] for e in life_list}
    assert life_exp_id in life_list_ids
    assert all_dept_exp_id in life_list_ids
    assert psych_exp_id not in life_list_ids

    # 3. Super Admin lists experts -> sees all three
    admin_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)).json()
    admin_list_ids = {e["id"] for e in admin_list}
    assert {psych_exp_id, life_exp_id, all_dept_exp_id}.issubset(admin_list_ids)

    # 4. Direct department_id query parameter bypass -> 403
    assert (
        await client.get(
            f"{settings.API_V1_STR}/users/experts?department_id={life_dept['id']}",
            headers=psych_head_headers,
        )
    ).status_code == 403
    assert (
        await client.get(
            f"{settings.API_V1_STR}/users/experts?department_id={psych_dept['id']}",
            headers=life_head_headers,
        )
    ).status_code == 403

    # 5. Direct expert ID access -> allowed for own/All Depts, 403 for other department
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=psych_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{all_dept_exp_id}", headers=psych_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{life_exp_id}", headers=psych_head_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=life_head_headers)).status_code == 403

    # 6. Direct workload endpoint -> 403 for other department
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{life_exp_id}/workload", headers=psych_head_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/workload", headers=psych_head_headers)).status_code == 200

    # 7. Workload summary scoping & filter bypass -> 403
    psych_ws = (await client.get(f"{settings.API_V1_STR}/users/experts/workload-summary", headers=psych_head_headers)).json()
    psych_ws_ids = {w["expert_id"] for w in psych_ws}
    assert psych_exp_id in psych_ws_ids
    assert all_dept_exp_id in psych_ws_ids
    assert life_exp_id not in psych_ws_ids
    assert (
        await client.get(
            f"{settings.API_V1_STR}/users/experts/workload-summary?department_id={life_dept['id']}",
            headers=psych_head_headers,
        )
    ).status_code == 403

    # 8. Dashboard analytics total_experts scoping
    admin_metrics = (await client.get(f"{settings.API_V1_STR}/analytics/dashboard", headers=admin_headers)).json()
    psych_metrics = (await client.get(f"{settings.API_V1_STR}/analytics/dashboard", headers=psych_head_headers)).json()
    assert psych_metrics["total_experts"] < admin_metrics["total_experts"]
    assert all(d["department_id"] == psych_dept["id"] for d in psych_metrics["department_stats"])

    # 9. /users endpoint cannot bypass expert isolation
    psych_users = (await client.get(f"{settings.API_V1_STR}/users?role_name=EXPERT", headers=psych_head_headers)).json()
    psych_user_ids = {u["id"] for u in psych_users}
    assert psych_exp_user["id"] in psych_user_ids
    assert all_dept_exp_user["id"] in psych_user_ids
    assert life_exp_user["id"] not in psych_user_ids
    assert (await client.get(f"{settings.API_V1_STR}/users/{life_exp_user['id']}", headers=psych_head_headers)).status_code == 403

    # 10. Assigning an All Departments expert to Psychology restricts visibility to Psych Head & Super Admin only
    upd_res = await client.put(
        f"{settings.API_V1_STR}/users/{all_dept_exp_user['id']}",
        headers=admin_headers,
        json={"role_names": ["EXPERT"], "department_ids": [psych_dept["id"]]},
    )
    assert upd_res.status_code == 200, upd_res.text
    assert upd_res.json()["roles"][0]["department_id"] == psych_dept["id"]

    # Now Life Head can no longer see the newly assigned Psychology expert
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{all_dept_exp_id}", headers=life_head_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{all_dept_exp_id}", headers=psych_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{all_dept_exp_id}", headers=admin_headers)).status_code == 200

    # 11. Department head cannot manually assign another department's expert to their question
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        headers=admin_headers,
        json={
            "question_text": "Psychology question for assignment check",
            "question_type": "TEXT",
            "primary_department_id": psych_dept["id"],
        },
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        headers=psych_head_headers,
        json={
            "question_id": q_id,
            "expert_id": life_exp_id,
            "assignment_method": "MANUAL",
        },
    )
    assert assign_res.status_code == 403


@pytest.mark.asyncio
async def test_super_admin_user_deletion_rules(client: AsyncClient):
    """Verify Super Admin user deletion permissions, self-delete block, last-SA block, and login denial."""
    admin_headers = await _admin_headers(client)
    admin_me = (await client.get(f"{settings.API_V1_STR}/auth/me", headers=admin_headers)).json()

    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")

    _, head_headers = await _create_user_with_role(
        client, admin_headers, "DEPARTMENT_HEAD", [psych_dept["id"]]
    )
    target_user, target_headers = await _create_user_with_role(
        client, admin_headers, "EXPERT", [psych_dept["id"]], password="DeleteMe2026!"
    )

    # 1. Department head attempts to delete a user -> 403
    assert (
        await client.delete(f"{settings.API_V1_STR}/users/{target_user['id']}", headers=head_headers)
    ).status_code == 403

    # 2. Super Admin attempts to delete self (and last SA) -> 400
    assert (
        await client.delete(f"{settings.API_V1_STR}/users/{admin_me['id']}", headers=admin_headers)
    ).status_code == 400

    # 3. Super Admin deletes an eligible user -> 204
    del_res = await client.delete(f"{settings.API_V1_STR}/users/{target_user['id']}", headers=admin_headers)
    assert del_res.status_code == 204

    # 4. Deleted/deactivated user's existing token is immediately rejected -> 401
    assert (await client.get(f"{settings.API_V1_STR}/auth/me", headers=target_headers)).status_code == 401

    # 5. Deleted/deactivated user attempts to log in -> 403
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": target_user["email"], "password": "DeleteMe2026!"},
    )
    assert login_res.status_code == 403

    # 6. User record is preserved (soft-deactivated, not hard-deleted)
    fetched = await client.get(f"{settings.API_V1_STR}/users/{target_user['id']}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["is_active"] is False
    assert fetched.json()["account_status"] == "DEACTIVATED"


@pytest.mark.asyncio
async def test_sub_admin_and_deputy_head_denied_expert_visibility(client: AsyncClient):
    """SUB_ADMIN and DEPUTY_HEAD must NOT automatically see department-specific experts."""
    admin_headers = await _admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")

    _, sub_admin_headers = await _create_user_with_role(client, admin_headers, "SUB_ADMIN", [])
    _, deputy_headers = await _create_user_with_role(
        client, admin_headers, "DEPUTY_HEAD", [psych_dept["id"]]
    )
    psych_exp_user, psych_exp_headers = await _create_user_with_role(
        client, admin_headers, "EXPERT", [psych_dept["id"]]
    )
    life_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [life_dept["id"]]
    )
    all_dept_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", []
    )

    psych_exp_id = await _get_expert_profile_id(client, admin_headers, psych_exp_user["id"])
    life_exp_id = await _get_expert_profile_id(client, admin_headers, life_exp_user["id"])
    all_dept_exp_id = await _get_expert_profile_id(client, admin_headers, all_dept_exp_user["id"])

    # SUB_ADMIN: cannot see any department-specific or All-Departments expert
    sub_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=sub_admin_headers)).json()
    sub_ids = {e["id"] for e in sub_list}
    assert psych_exp_id not in sub_ids
    assert life_exp_id not in sub_ids
    assert all_dept_exp_id not in sub_ids
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=sub_admin_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{life_exp_id}", headers=sub_admin_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts?department_id={psych_dept['id']}", headers=sub_admin_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/workload-summary", headers=sub_admin_headers)).json() == []
    assert (await client.get(f"{settings.API_V1_STR}/users/{psych_exp_user['id']}", headers=sub_admin_headers)).status_code == 403

    # SUB_ADMIN cannot generate expert link token (restricted to SUPER_ADMIN)
    assert (
        await client.post(
            f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/generate-link-token",
            headers=sub_admin_headers,
        )
    ).status_code == 403

    # DEPUTY_HEAD: does NOT automatically get expert visibility even in own department
    dep_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=deputy_headers)).json()
    dep_ids = {e["id"] for e in dep_list}
    assert psych_exp_id not in dep_ids
    assert life_exp_id not in dep_ids
    assert all_dept_exp_id not in dep_ids
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=deputy_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{life_exp_id}", headers=deputy_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts?department_id={psych_dept['id']}", headers=deputy_headers)).status_code == 403

    # Ordinary EXPERT: only sees self, NOT All Departments or other dept experts
    exp_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=psych_exp_headers)).json()
    exp_ids = {e["id"] for e in exp_list}
    assert exp_ids == {psych_exp_id}
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{all_dept_exp_id}", headers=psych_exp_headers)).status_code == 403


@pytest.mark.asyncio
async def test_multi_department_and_mixed_null_expert_visibility(client: AsyncClient, db_session):
    """Multi-department expert uses intersection rule; mixed NULL + non-NULL is NOT All Departments."""
    from sqlalchemy import select
    from app.models.models import Role, UserRole

    admin_headers = await _admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")
    faith_dept = next(d for d in depts if d["name_am"] == "ዕቅበተ እምነት")

    _, psych_head_headers = await _create_user_with_role(client, admin_headers, "DEPARTMENT_HEAD", [psych_dept["id"]])
    _, life_head_headers = await _create_user_with_role(client, admin_headers, "DEPARTMENT_HEAD", [life_dept["id"]])
    _, faith_head_headers = await _create_user_with_role(client, admin_headers, "DEPARTMENT_HEAD", [faith_dept["id"]])

    # Expert assigned to Psychology + Life + an extra NULL-dept role row
    multi_user, _ = await _create_user_with_role(client, admin_headers, "EXPERT", [psych_dept["id"]])
    expert_role = (await db_session.execute(select(Role).where(Role.role_name == "EXPERT"))).scalars().first()
    db_session.add(UserRole(user_id=multi_user["id"], role_id=expert_role.id, department_id=life_dept["id"]))
    db_session.add(UserRole(user_id=multi_user["id"], role_id=expert_role.id, department_id=None))
    await db_session.commit()

    multi_exp_id = await _get_expert_profile_id(client, admin_headers, multi_user["id"])

    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{multi_exp_id}", headers=psych_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{multi_exp_id}", headers=life_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{multi_exp_id}", headers=faith_head_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{multi_exp_id}", headers=admin_headers)).status_code == 200


@pytest.mark.asyncio
async def test_answers_api_department_authorization(client: AsyncClient):
    """GET /answers/question/{id} and POST /answers/{id}/deliver must enforce department isolation."""
    admin_headers = await _admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")

    _, psych_head_headers = await _create_user_with_role(client, admin_headers, "DEPARTMENT_HEAD", [psych_dept["id"]])
    _, life_head_headers = await _create_user_with_role(client, admin_headers, "DEPARTMENT_HEAD", [life_dept["id"]])
    _, sub_admin_headers = await _create_user_with_role(client, admin_headers, "SUB_ADMIN", [])
    _, deputy_headers = await _create_user_with_role(client, admin_headers, "DEPUTY_HEAD", [life_dept["id"]])
    life_exp_user, life_exp_headers = await _create_user_with_role(client, admin_headers, "EXPERT", [life_dept["id"]])
    _, other_exp_headers = await _create_user_with_role(client, admin_headers, "EXPERT", [psych_dept["id"]])

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        headers=admin_headers,
        json={
            "question_text": "Life department confidential question",
            "question_type": "TEXT",
            "primary_department_id": life_dept["id"],
        },
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]

    # Assign Life expert and submit answer
    life_exp_id = await _get_expert_profile_id(client, admin_headers, life_exp_user["id"])
    assert (
        await client.post(
            f"{settings.API_V1_STR}/assignments",
            headers=life_head_headers,
            json={"question_id": q_id, "expert_id": life_exp_id, "assignment_method": "MANUAL"},
        )
    ).status_code == 201

    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        headers=life_exp_headers,
        json={"question_id": q_id, "answer_text": "Life answer text", "submit_for_review": True},
    )
    assert ans_res.status_code == 201
    ans_id = ans_res.json()["id"]

    # GET /answers/question/{id}: Life Head, assigned Expert, Super Admin allowed; Psych Head, SUB_ADMIN, DEPUTY_HEAD, other Expert denied
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=admin_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=life_head_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=life_exp_headers)).status_code == 200
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=psych_head_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=sub_admin_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=deputy_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/answers/question/{q_id}", headers=other_exp_headers)).status_code == 403

    # POST /answers/{id}/deliver: Psychology Head denied on Life answer
    assert (
        await client.post(f"{settings.API_V1_STR}/answers/{ans_id}/deliver", headers=psych_head_headers)
    ).status_code == 403


@pytest.mark.asyncio
async def test_delegated_deputy_assigns_without_gaining_expert_visibility(client: AsyncClient):
    """Explicit delegation allows same-dept assignment only — never general or cross-dept visibility."""
    admin_headers = await _admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")

    await client.put(
        f"{settings.API_V1_STR}/departments/{psych_dept['id']}",
        json={"deputy_can_assign": False},
        headers=admin_headers,
    )

    _, deputy_headers = await _create_user_with_role(
        client, admin_headers, "DEPUTY_HEAD", [psych_dept["id"]]
    )
    psych_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [psych_dept["id"]]
    )
    life_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [life_dept["id"]]
    )
    psych_exp_id = await _get_expert_profile_id(client, admin_headers, psych_exp_user["id"])
    life_exp_id = await _get_expert_profile_id(client, admin_headers, life_exp_user["id"])

    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        headers=admin_headers,
        json={
            "question_text": "Delegated deputy test question",
            "question_type": "TEXT",
            "primary_department_id": psych_dept["id"],
        },
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]

    # 1. No delegation -> 403
    assert (
        await client.post(
            f"{settings.API_V1_STR}/assignments",
            headers=deputy_headers,
            json={"question_id": q_id, "expert_id": psych_exp_id, "assignment_method": "MANUAL"},
        )
    ).status_code == 403

    # 2. Explicit delegation -> 201 for same-dept expert
    assert (
        await client.put(
            f"{settings.API_V1_STR}/departments/{psych_dept['id']}",
            json={"deputy_can_assign": True},
            headers=admin_headers,
        )
    ).status_code == 200
    assert (
        await client.post(
            f"{settings.API_V1_STR}/assignments",
            headers=deputy_headers,
            json={"question_id": q_id, "expert_id": psych_exp_id, "assignment_method": "MANUAL"},
        )
    ).status_code == 201

    # 3. Delegation does NOT grant cross-dept assignment or general expert visibility
    assert (
        await client.post(
            f"{settings.API_V1_STR}/assignments",
            headers=deputy_headers,
            json={"question_id": q_id, "expert_id": life_exp_id, "assignment_method": "MANUAL"},
        )
    ).status_code == 403
    dep_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=deputy_headers)).json()
    dep_ids = {e["id"] for e in dep_list}
    assert psych_exp_id not in dep_ids
    assert life_exp_id not in dep_ids
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=deputy_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{life_exp_id}", headers=deputy_headers)).status_code == 403


@pytest.mark.asyncio
async def test_sub_admin_specialization_exception_does_not_leak_expert_visibility(client: AsyncClient):
    """SUB_ADMIN can assign/remove specializations without gaining cross-dept expert visibility."""
    admin_headers = await _admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    life_dept = next(d for d in depts if d["name_am"] == "የሕይወት")
    spec_id = psych_dept["specializations"][0]["id"]

    _, sub_admin_headers = await _create_user_with_role(client, admin_headers, "SUB_ADMIN", [])
    _, life_head_headers = await _create_user_with_role(
        client, admin_headers, "DEPARTMENT_HEAD", [life_dept["id"]]
    )
    psych_exp_user, _ = await _create_user_with_role(
        client, admin_headers, "EXPERT", [psych_dept["id"]]
    )
    psych_exp_id = await _get_expert_profile_id(client, admin_headers, psych_exp_user["id"])

    # 1. SUB_ADMIN can assign and remove specialization (restored workflow)
    add_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/specializations",
        headers=sub_admin_headers,
        json={"specialization_ids": [spec_id]},
    )
    assert add_res.status_code == 200, add_res.text
    assigned_spec_row_id = add_res.json()["specializations"][0]["id"]

    del_res = await client.delete(
        f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/specializations/{assigned_spec_row_id}",
        headers=sub_admin_headers,
    )
    assert del_res.status_code == 200, del_res.text

    # 2. SUB_ADMIN STILL has NO general cross-department expert visibility
    sub_list = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=sub_admin_headers)).json()
    assert psych_exp_id not in {e["id"] for e in sub_list}
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}", headers=sub_admin_headers)).status_code == 403
    assert (await client.get(f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/workload", headers=sub_admin_headers)).status_code == 403

    # 3. Other department head (Life) STILL cannot assign/remove specializations on Psychology expert
    assert (
        await client.post(
            f"{settings.API_V1_STR}/users/experts/{psych_exp_id}/specializations",
            headers=life_head_headers,
            json={"specialization_ids": [spec_id]},
        )
    ).status_code == 403
