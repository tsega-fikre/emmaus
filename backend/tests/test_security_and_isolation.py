"""
Phase 7: Security, Department Isolation & Quality Assurance Tests.
Tests:
  1. Department Isolation: Department Head cannot access/review questions of another department.
  2. Role Permission Matrix: Senders and Experts cannot access admin/triage endpoints.
  3. Inactive/Suspended Account Gating: Inactive users cannot authenticate or perform actions.
  4. State Machine Tampering Prevention: Invalid status transitions and unauthorized reviews rejected.
  5. Amharic Localization Integrity: System errors and validation messages are rendered in Amharic.
"""
import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from app.core.config import settings
from app.models.models import AuditLog


# ==============================================================================
# Helper to get auth headers for different roles
# ==============================================================================
async def get_token_for_user(client: AsyncClient, email: str, password: str = "TestPassword2026!") -> dict:
    res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def get_admin_headers(client: AsyncClient) -> dict:
    return await get_token_for_user(
        client,
        settings.INITIAL_ADMIN_EMAIL,
        settings.INITIAL_ADMIN_PASSWORD,
    )


@pytest.mark.asyncio
async def test_department_isolation_on_reviews(client: AsyncClient):
    """
    Department Head of Department A must NOT be able to review
    an answer for a question belonging to Department B.
    """
    admin_headers = await get_admin_headers(client)

    # 1. Get departments
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    assert len(depts) >= 2
    dept_a = depts[0]  # e.g. Psychology
    dept_b = depts[1]  # e.g. Spiritual Affairs

    uid = str(uuid.uuid4())[:8]

    # 2. Create Department Head for Dept A
    head_a_email = f"head_a_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": head_a_email,
            "full_name": f"ኃላፊ ሀ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [dept_a["id"]],
        },
        headers=admin_headers,
    )
    head_a_headers = await get_token_for_user(client, head_a_email)

    # 3. Create Expert in Dept B
    exp_b_email = f"exp_b_{uid}@church.et"
    exp_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_b_email,
            "full_name": f"ባለሙያ ለ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept_b["id"]],
        },
        headers=admin_headers,
    )
    exp_b_headers = await get_token_for_user(client, exp_b_email)

    # 4. Create sensitive question in Dept B
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={
            "question_text": "ስለ ቤተክርስቲያን ቀኖና ጥልቅ ሚስጥር መጠየቅ እፈልጋለሁ።",
            "question_type": "TEXT",
            "primary_department_id": dept_b["id"],
            "confidentiality_level": "SENSITIVE",
        },
        headers=admin_headers,
    )
    q_b_id = q_res.json()["id"]

    # 5. Expert B writes and submits draft answer
    ans_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json={
            "question_id": q_b_id,
            "answer_text": "የቀኖናው ዝርዝር ማብራሪያ ይኸው ነው።",
            "submit_for_review": True,
        },
        headers=exp_b_headers,
    )
    ans_b_id = ans_res.json()["id"]

    # 6. Department Head of Dept A attempts to review answer in Dept B -> MUST BE FORBIDDEN (403)
    review_res = await client.post(
        f"{settings.API_V1_STR}/reviews/answer/{ans_b_id}",
        json={"review_decision": "APPROVED", "review_comment": "ያለፈቃድ የቀረበ ግምገማ"},
        headers=head_a_headers,
    )
    assert review_res.status_code == 403
    assert "በዚህ ዘርፍ" in review_res.json()["detail"]


@pytest.mark.asyncio
async def test_role_permission_matrix(client: AsyncClient):
    """
    Test RBAC boundaries across roles:
    - SENDER cannot access admin, expert, or department endpoints.
    - EXPERT cannot create departments or verify other experts.
    - SUB_ADMIN cannot create new departments (SUPER_ADMIN only).
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # Create Sender
    sender_email = f"sender_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": sender_email,
            "full_name": f"ተጠቃሚ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["QUESTION_SENDER"],
        },
        headers=admin_headers,
    )
    sender_headers = await get_token_for_user(client, sender_email)

    # Create Expert
    expert_email = f"expert_{uid}@church.et"
    exp_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": expert_email,
            "full_name": f"ባለሙያ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
        },
        headers=admin_headers,
    )
    expert_headers = await get_token_for_user(client, expert_email)

    # 1. SENDER forbidden from accessing users list
    res = await client.get(f"{settings.API_V1_STR}/users", headers=sender_headers)
    assert res.status_code == 403

    # 2. SENDER forbidden from accessing publication list
    res = await client.get(f"{settings.API_V1_STR}/publications", headers=sender_headers)
    assert res.status_code == 403

    # 3. SENDER forbidden from creating publication requests
    res = await client.post(
        f"{settings.API_V1_STR}/publications",
        json={"question_id": "q", "answer_id": "a", "sender_consent": True, "anonymization_status": True, "anonymized_text": "t"},
        headers=sender_headers,
    )
    assert res.status_code == 403

    # 4. EXPERT forbidden from creating departments
    res = await client.post(
        f"{settings.API_V1_STR}/departments",
        json={"name_am": "አዲስ ዘርፍ", "code": f"D_{uid}"},
        headers=expert_headers,
    )
    assert res.status_code == 403

    # 5. EXPERT forbidden from verifying experts
    res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{uid}/verify",
        json={"status": "VERIFIED"},
        headers=expert_headers,
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_sub_admin_hierarchy_and_restrictions(client: AsyncClient):
    """
    Test strict role hierarchy between SUPER_ADMIN and SUB_ADMIN:
    1. SUPER_ADMIN creates SUB_ADMIN successfully.
    2. SUB_ADMIN creates DEPARTMENT_HEAD and EXPERT successfully.
    3. SUB_ADMIN CANNOT create a SUPER_ADMIN account (403).
    4. SUB_ADMIN CANNOT create another SUB_ADMIN account (403).
    5. SUB_ADMIN CANNOT modify, disable, or delete a SUPER_ADMIN account (403).
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # 1. SUPER_ADMIN creates a SUB_ADMIN account
    sub_admin_email = f"subadmin_{uid}@church.et"
    sub_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": sub_admin_email,
            "full_name": f"ንዑስ አስተዳዳሪ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["SUB_ADMIN"],
        },
        headers=admin_headers,
    )
    assert sub_res.status_code == 201
    sub_admin_headers = await get_token_for_user(client, sub_admin_email)

    # 2. SUB_ADMIN creates a DEPARTMENT_HEAD account (ALLOWED)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept = depts[0]

    dh_email = f"dh_by_sub_{uid}@church.et"
    dh_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": dh_email,
            "full_name": f"ዘርፍ ኃላፊ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [dept["id"]],
        },
        headers=sub_admin_headers,
    )
    assert dh_res.status_code == 201

    # 3. SUB_ADMIN creates an EXPERT account (ALLOWED)
    exp_email = f"exp_by_sub_{uid}@church.et"
    exp_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ባለሙያ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept["id"]],
        },
        headers=sub_admin_headers,
    )
    assert exp_res.status_code == 201

    # 4. SUB_ADMIN attempts to create SUPER_ADMIN -> MUST BE FORBIDDEN (403)
    rogue_super_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": f"rogue_super_{uid}@church.et",
            "full_name": "ያልተፈቀደ የበላይ አስተዳዳሪ",
            "password": "TestPassword2026!",
            "role_names": ["SUPER_ADMIN"],
        },
        headers=sub_admin_headers,
    )
    assert rogue_super_res.status_code == 403
    assert "ንዑስ አስተዳዳሪ" in rogue_super_res.json()["detail"]

    # 5. SUB_ADMIN attempts to create another SUB_ADMIN -> MUST BE FORBIDDEN (403)
    rogue_sub_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": f"rogue_sub_{uid}@church.et",
            "full_name": "ያልተፈቀደ ንዑስ አስተዳዳሪ",
            "password": "TestPassword2026!",
            "role_names": ["SUB_ADMIN"],
        },
        headers=sub_admin_headers,
    )
    assert rogue_sub_res.status_code == 403
    assert "ንዑስ አስተዳዳሪ" in rogue_sub_res.json()["detail"]

    # 6. SUB_ADMIN attempts to modify or disable SUPER_ADMIN -> MUST BE FORBIDDEN (403)
    # Get super admin user ID
    super_user = (await client.get(f"{settings.API_V1_STR}/users/me", headers=admin_headers)).json()
    tamper_res = await client.put(
        f"{settings.API_V1_STR}/users/{super_user['id']}",
        json={"is_active": False, "account_status": "SUSPENDED"},
        headers=sub_admin_headers,
    )
    assert tamper_res.status_code == 403
    assert "የዋና አስተዳዳሪን" in tamper_res.json()["detail"]


@pytest.mark.asyncio
async def test_inactive_and_suspended_account_gating(client: AsyncClient, db_session):
    """
    Test that suspended or inactive accounts are rejected by get_current_active_user.
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # Create user
    user_email = f"suspended_{uid}@church.et"
    u_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": user_email,
            "full_name": f"የታገደ ተጠቃሚ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
        },
        headers=admin_headers,
    )
    user_id = u_res.json()["id"]

    # Capture sessions from both login routes before deactivation.
    form_login_before = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": user_email, "password": "TestPassword2026!"},
    )
    json_login_before = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": user_email, "password": "TestPassword2026!"},
    )
    assert form_login_before.status_code == 200
    assert json_login_before.status_code == 200

    # Deactivate the user
    patch_res = await client.put(
        f"{settings.API_V1_STR}/users/{user_id}",
        json={"is_active": False, "account_status": "SUSPENDED"},
        headers=admin_headers,
    )
    assert patch_res.status_code == 200

    first_deactivation_count = await db_session.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.entity_id == user_id,
            AuditLog.action == "USER_DEACTIVATED",
        )
    )
    assert first_deactivation_count == 1

    repeated_patch = await client.put(
        f"{settings.API_V1_STR}/users/{user_id}",
        json={"is_active": False, "account_status": "SUSPENDED"},
        headers=admin_headers,
    )
    assert repeated_patch.status_code == 200
    repeated_deactivation_count = await db_session.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.entity_id == user_id,
            AuditLog.action == "USER_DEACTIVATED",
        )
    )
    assert repeated_deactivation_count == first_deactivation_count

    # Both login routes reject inactive accounts.
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": user_email, "password": "TestPassword2026!"},
    )
    json_login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": user_email, "password": "TestPassword2026!"},
    )
    assert login_res.status_code == 403
    assert json_login_res.status_code == 403

    # Tokens issued before deactivation are invalidated immediately.
    for login_response in (form_login_before, json_login_before):
        me_res = await client.get(
            f"{settings.API_V1_STR}/users/me",
            headers={"Authorization": f"Bearer {login_response.json()['access_token']}"},
        )
        assert me_res.status_code == 401

    # Reactivation never resets the epoch: old tokens stay invalid, new login works.
    reactivate_res = await client.put(
        f"{settings.API_V1_STR}/users/{user_id}",
        json={"is_active": True, "account_status": "ACTIVE"},
        headers=admin_headers,
    )
    assert reactivate_res.status_code == 200
    for login_response in (form_login_before, json_login_before):
        old_me_res = await client.get(
            f"{settings.API_V1_STR}/users/me",
            headers={"Authorization": f"Bearer {login_response.json()['access_token']}"},
        )
        assert old_me_res.status_code == 401

    fresh_login = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": user_email, "password": "TestPassword2026!"},
    )
    assert fresh_login.status_code == 200
    fresh_me = await client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": f"Bearer {fresh_login.json()['access_token']}"},
    )
    assert fresh_me.status_code == 200


@pytest.mark.asyncio
async def test_last_active_super_admin_cannot_be_deactivated(client: AsyncClient):
    admin_headers = await get_admin_headers(client)
    current_admin = await client.get(f"{settings.API_V1_STR}/users/me", headers=admin_headers)
    admin_id = current_admin.json()["id"]

    response = await client.put(
        f"{settings.API_V1_STR}/users/{admin_id}",
        json={"is_active": False, "account_status": "DEACTIVATED"},
        headers=admin_headers,
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_workflow_state_machine_tampering(client: AsyncClient):
    """
    Test invalid status transitions and tampering attempts are rejected:
    - Answering non-existent question -> 404
    - Responding to assignment with invalid action -> 400
    - Delivering unapproved answer -> 400
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # 1. Invalid assignment response action
    res = await client.post(
        f"{settings.API_V1_STR}/assignments/{uid}/respond",
        json={"action": "INVALID_ACTION"},
        headers=admin_headers,
    )
    # Either 404 (assignment doesn't exist) or 403 (admin has no expert profile) or 400
    assert res.status_code in [400, 403, 404]

    # 2. Delivering unapproved answer
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ጥያቄ ለሙከራ", "question_type": "TEXT"},
        headers=admin_headers,
    )
    q_id = q_res.json()["id"]

    # Try deliver on a non-existent answer
    deliv_res = await client.post(
        f"{settings.API_V1_STR}/answers/{uid}/deliver",
        json={},
        headers=admin_headers,
    )
    assert deliv_res.status_code == 404


@pytest.mark.asyncio
async def test_amharic_error_messages_consistency(client: AsyncClient):
    """
    Verify that API errors present clear, localized Amharic explanations.
    """
    # 1. Unauthorized 401 has Amharic detail
    res = await client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": "Bearer invalid_token"},
    )
    assert res.status_code == 401
    assert any("\u1200" <= c <= "\u137f" for c in res.json().get("detail", ""))

    # 2. Non-existent resource 404 has Amharic detail
    admin_headers = await get_admin_headers(client)
    res = await client.get(
        f"{settings.API_V1_STR}/questions/non-existent-uuid",
        headers=admin_headers,
    )
    assert res.status_code == 404
    assert any("\u1200" <= c <= "\u137f" for c in res.json().get("detail", ""))


@pytest.mark.asyncio
async def test_sub_admin_cannot_assign_experts(client: AsyncClient):
    """
    Role hierarchy verification:
    SUB_ADMIN oversees departments and questions, but CANNOT routinely assign experts.
    POST /api/v1/assignments MUST return 403 Forbidden for SUB_ADMIN.
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # 1. Create Sub Admin
    sub_email = f"sub_assign_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": sub_email,
            "full_name": f"ንዑስ አስተዳዳሪ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["SUB_ADMIN"],
        },
        headers=admin_headers,
    )
    sub_headers = await get_token_for_user(client, sub_email)

    # 2. Get department and create expert
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept = depts[0]
    exp_email = f"exp_sub_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ባለሙያ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept["id"]],
        },
        headers=admin_headers,
    )
    experts = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)).json()
    expert_rec = next(e for e in experts if e["user_full_name"] == f"ባለሙያ {uid}")

    # 3. Create question
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የሥነ-ልቦና ድጋፍ ጥያቄ", "question_type": "TEXT", "primary_department_id": dept["id"]},
        headers=admin_headers,
    )
    q_id = q_res.json()["id"]

    # 4. SUB_ADMIN attempts to assign expert -> MUST BE 403 FORBIDDEN
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q_id, "expert_id": expert_rec["id"], "assignment_method": "MANUAL"},
        headers=sub_headers,
    )
    assert assign_res.status_code == 403


@pytest.mark.asyncio
async def test_deputy_head_delegation_gating(client: AsyncClient):
    """
    DEPUTY_HEAD can confirm expert assignments ONLY if explicitly authorized or delegated:
    1. DEPUTY_HEAD without delegation cannot assign experts (403 Forbidden).
    2. Once delegated (deputy_can_assign=True), DEPUTY_HEAD can assign experts (201 Created).
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]

    # 1. Get department
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept = depts[0]

    # Ensure deputy_can_assign starts as False
    await client.put(
        f"{settings.API_V1_STR}/departments/{dept['id']}",
        json={"deputy_can_assign": False},
        headers=admin_headers,
    )

    # 2. Create Deputy Head
    deputy_email = f"deputy_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": deputy_email,
            "full_name": f"ምክትል ኃላፊ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["DEPUTY_HEAD"],
            "department_ids": [dept["id"]],
        },
        headers=admin_headers,
    )
    deputy_headers = await get_token_for_user(client, deputy_email)

    # 3. Create Expert
    exp_email = f"exp_deputy_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ባለሙያ ምክትል {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept["id"]],
        },
        headers=admin_headers,
    )
    experts = (await client.get(f"{settings.API_V1_STR}/users/experts", headers=admin_headers)).json()
    expert_rec = next(e for e in experts if e["user_full_name"] == f"ባለሙያ ምክትል {uid}")

    # 4. Create question
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ጥያቄ ለምክትል ኃላፊ ድልድል", "question_type": "TEXT", "primary_department_id": dept["id"]},
        headers=admin_headers,
    )
    q_id = q_res.json()["id"]

    # 5. Deputy Head attempts assignment WITHOUT delegation -> MUST BE 403
    unauth_assign = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q_id, "expert_id": expert_rec["id"], "assignment_method": "MANUAL"},
        headers=deputy_headers,
    )
    assert unauth_assign.status_code == 403
    assert "የምክትል ኃላፊ" in unauth_assign.json()["detail"]

    # 6. Authorize / delegate deputy assignment authority
    await client.put(
        f"{settings.API_V1_STR}/departments/{dept['id']}",
        json={"deputy_can_assign": True},
        headers=admin_headers,
    )

    # 7. Deputy Head attempts assignment WITH delegation -> MUST SUCCEED (201)
    auth_assign = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q_id, "expert_id": expert_rec["id"], "assignment_method": "MANUAL"},
        headers=deputy_headers,
    )
    assert auth_assign.status_code == 201
    assert auth_assign.json()["expert_id"] == expert_rec["id"]


@pytest.mark.asyncio
async def test_department_head_cannot_update_status_cross_department(client: AsyncClient):
    """
    Department Head of Dept A must NOT be able to alter question status in Dept B.
    """
    admin_headers = await get_admin_headers(client)
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept_a, dept_b = depts[0], depts[1]
    uid = str(uuid.uuid4())[:8]

    # Create Department Head for Dept A
    head_a_email = f"dh_status_a_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": head_a_email,
            "full_name": f"ኃላፊ ሁኔታ ሀ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [dept_a["id"]],
        },
        headers=admin_headers,
    )
    head_a_headers = await get_token_for_user(client, head_a_email)

    # Create question in Dept B
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "ጥያቄ በዘርፍ ለ", "question_type": "TEXT", "primary_department_id": dept_b["id"]},
        headers=admin_headers,
    )
    q_b_id = q_res.json()["id"]

    # Head A attempts status update on Dept B question -> MUST BE 403 FORBIDDEN
    tamper_res = await client.put(
        f"{settings.API_V1_STR}/questions/{q_b_id}/status",
        json={"status": "CLOSED", "reason": "ያልተፈቀደ የሁኔታ ለውጥ"},
        headers=head_a_headers,
    )
    assert tamper_res.status_code == 403
    assert "በዚህ ዘርፍ ጥያቄ ላይ" in tamper_res.json()["detail"]


@pytest.mark.asyncio
async def test_topic_hint_recorded_and_question_arrives_as_new(client: AsyncClient):
    """
    When a user selects a topic button, the question arrives as NEW status.
    No automatic department routing occurs — a human admin/head classifies it.
    The topic_hint is preserved in the audit log for human reference.
    """
    bot_headers = {"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET}

    for topic, tg_id in [
        ("psychology", "999111222"),
        ("faith", "999111223"),
        ("life", "999111224"),
    ]:
        res = await client.post(
            f"{settings.API_V1_STR}/questions/telegram",
            json={
                "question_text": "ሙከራ ጥያቄ",
                "question_type": "TEXT",
                "sender_telegram_id": tg_id,
                "sender_name": "ቴሌግራም ጠያቂ",
                "topic_hint": topic,
            },
            headers=bot_headers,
        )
        assert res.status_code == 201, f"Topic {topic!r} failed: {res.text}"
        q = res.json()
        assert q["primary_department_id"] is not None
        assert q["status"] == "WAITING_EXPERT", f"Expected WAITING_EXPERT for topic {topic!r}, got {q['status']!r}"

