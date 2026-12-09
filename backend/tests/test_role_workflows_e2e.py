import pytest
from httpx import AsyncClient
from app.core.config import settings
from sqlalchemy import func, select
from app.models.models import AIClassification, Attachment, AuditLog, Question, QuestionMessage

@pytest.mark.asyncio
async def test_complete_role_based_workflow_and_security(client: AsyncClient, db_session):
    """
    Complete end-to-end audit and verification of all 6 roles:
    1. SUPER_ADMIN
    2. SUB_ADMIN
    3. DEPARTMENT_HEAD
    4. DEPUTY_HEAD
    5. EXPERT
    6. QUESTION_SENDER
    """
    # -------------------------------------------------------------------------
    # STEP 1: Super Admin Login
    # -------------------------------------------------------------------------
    sa_login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert sa_login_res.status_code == 200, sa_login_res.text
    sa_token = sa_login_res.json()["access_token"]
    sa_headers = {"Authorization": f"Bearer {sa_token}"}

    # Fetch departments
    dept_res = await client.get(f"{settings.API_V1_STR}/departments")
    assert dept_res.status_code == 200
    departments = dept_res.json()
    psych_dept = next(d for d in departments if d["name_en"] == "Psychology")
    church_dept = next(d for d in departments if d["name_en"] == "ዕቅበተ እምነት")

    # -------------------------------------------------------------------------
    # STEP 2: Super Admin creates Sub Admin
    # -------------------------------------------------------------------------
    sub_admin_email = "subadmin.test@church.et"
    sub_admin_pwd = "SubAdminSecurePass123!"
    sub_admin_create_res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sa_headers,
        json={
            "email": sub_admin_email,
            "full_name": "Ato Yohannes Tesfaye",
            "password": sub_admin_pwd,
            "role_names": ["SUB_ADMIN"],
            "language": "am",
        },
    )
    assert sub_admin_create_res.status_code == 201, sub_admin_create_res.text
    sub_admin_data = sub_admin_create_res.json()
    sub_admin_id = sub_admin_data["id"]

    # -------------------------------------------------------------------------
    # STEP 3: Sub Admin Login
    # -------------------------------------------------------------------------
    sub_login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": sub_admin_email, "password": sub_admin_pwd},
    )
    assert sub_login_res.status_code == 200
    sub_token = sub_login_res.json()["access_token"]
    sub_headers = {"Authorization": f"Bearer {sub_token}"}

    # -------------------------------------------------------------------------
    # SECURITY TESTS FOR SUB_ADMIN RESTRICTIONS:
    # -------------------------------------------------------------------------
    # A. Sub Admin CANNOT create a Super Admin
    forbid_super_create = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": "rogue.super@church.et",
            "full_name": "Rogue Super Admin",
            "password": "Password123!",
            "role_names": ["SUPER_ADMIN"],
        },
    )
    assert forbid_super_create.status_code == 403

    # B. Sub Admin CANNOT create another Sub Admin
    forbid_sub_create = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": "another.subadmin@church.et",
            "full_name": "Another Sub Admin",
            "password": "Password123!",
            "role_names": ["SUB_ADMIN"],
        },
    )
    assert forbid_sub_create.status_code == 403

    # C. Sub Admin CANNOT modify or deactivate Super Admin
    me_res = await client.get(f"{settings.API_V1_STR}/users/me", headers=sa_headers)
    sa_id = me_res.json()["id"]
    forbid_super_modify = await client.put(
        f"{settings.API_V1_STR}/users/{sa_id}",
        headers=sub_headers,
        json={"is_active": False, "account_status": "SUSPENDED"},
    )
    assert forbid_super_modify.status_code == 403

    # D. Sub Admin CANNOT modify another Sub Admin account
    # Create a second Sub Admin via Super Admin
    sub2_email = "subadmin2.test@church.et"
    sub2_create = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sa_headers,
        json={
            "email": sub2_email,
            "full_name": "Second Sub Admin",
            "password": "Password123!",
            "role_names": ["SUB_ADMIN"],
        },
    )
    assert sub2_create.status_code == 201
    sub2_id = sub2_create.json()["id"]

    # Seed representative historical rows in the isolated test database. The
    # account DELETE route must not cascade into any of these records.
    preserved_question = Question(
        ticket_number="PHASE1-USER-DEACTIVATION",
        sender_id=sub2_id,
        question_text="Test fixture record",
    )
    db_session.add(preserved_question)
    await db_session.flush()
    db_session.add_all([
        AIClassification(question_id=preserved_question.id, confidence_score=0.9),
        QuestionMessage(
            question_id=preserved_question.id,
            sender_id=sub2_id,
            content="Test fixture message",
        ),
        Attachment(
            question_id=preserved_question.id,
            file_name="fixture.txt",
            file_type="text/plain",
            file_path="isolated-test/fixture.txt",
        ),
    ])
    await db_session.commit()

    forbid_sub_modify = await client.put(
        f"{settings.API_V1_STR}/users/{sub2_id}",
        headers=sub_headers,
        json={"full_name": "Hacked Name"},
    )
    assert forbid_sub_modify.status_code == 403

    # -------------------------------------------------------------------------
    # STEP 4: Sub Admin creates Department Head, Deputy Head, and Expert
    # -------------------------------------------------------------------------
    # Create Department Head for Psychology
    dept_head_email = "depthead.psych@church.et"
    dept_head_pwd = "HeadPass123!"
    head_create_res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": dept_head_email,
            "full_name": "Dr. Girma Bekele",
            "password": dept_head_pwd,
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [psych_dept["id"]],
            "language": "am",
        },
    )
    assert head_create_res.status_code == 201
    dept_head_id = head_create_res.json()["id"]

    # Create Deputy Head for Psychology
    deputy_email = "deputy.psych@church.et"
    deputy_pwd = "DeputyPass123!"
    deputy_create_res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": deputy_email,
            "full_name": "W/ro Rahel Tadesse",
            "password": deputy_pwd,
            "role_names": ["DEPUTY_HEAD"],
            "department_ids": [psych_dept["id"]],
            "language": "am",
        },
    )
    assert deputy_create_res.status_code == 201

    # Create Department Head for Church/Spiritual (for cross-department isolation tests)
    church_head_email = "depthead.church@church.et"
    church_head_pwd = "ChurchPass123!"
    church_head_create = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": church_head_email,
            "full_name": "Liqe Tiguhan Haile",
            "password": church_head_pwd,
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [church_dept["id"]],
            "language": "am",
        },
    )
    assert church_head_create.status_code == 201

    # Create Expert for Psychology
    expert_email = "expert.psych@church.et"
    expert_pwd = "ExpertPass123!"
    expert_create_res = await client.post(
        f"{settings.API_V1_STR}/users",
        headers=sub_headers,
        json={
            "email": expert_email,
            "full_name": "Dr. Mesfin Ayele",
            "password": expert_pwd,
            "role_names": ["EXPERT"],
            "department_ids": [psych_dept["id"]],
            "language": "am",
        },
    )
    assert expert_create_res.status_code == 201
    expert_user_id = expert_create_res.json()["id"]

    # Retrieve expert profile
    expert_login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": expert_email, "password": expert_pwd},
    )
    assert expert_login_res.status_code == 200
    expert_token = expert_login_res.json()["access_token"]
    expert_headers = {"Authorization": f"Bearer {expert_token}"}

    expert_me = await client.get(f"{settings.API_V1_STR}/users/me", headers=expert_headers)
    expert_profile_id = expert_me.json()["expert_profile_id"]
    assert expert_profile_id is not None

    # Sub Admin assigns specialization to Expert
    spec_id = psych_dept["specializations"][0]["id"]
    assign_spec_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_profile_id}/specializations",
        headers=sub_headers,
        json={"specialization_ids": [spec_id]},
    )
    assert assign_spec_res.status_code == 200

    # -------------------------------------------------------------------------
    # STEP 5: Telegram User submits Question
    # -------------------------------------------------------------------------
    telegram_user_id = "777888999"
    telegram_sender_name = "Brother Petros"
    submit_q_res = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        json={
            "question_text": "በጭንቀትና በተስፋ መቁረጥ ውስጥ ነኝ፤ የሥነ-ልቦና ምክር እፈልጋለሁ።",
            "question_type": "TEXT",
            "sender_telegram_id": telegram_user_id,
            "sender_name": telegram_sender_name,
            "topic_hint": "psychology",
        },
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
    )
    assert submit_q_res.status_code == 201
    question_data = submit_q_res.json()
    question_id = question_data["id"]
    ticket_number = question_data["ticket_number"]

    # Set question to Psychology department and sensitive so it requires review
    classify_res = await client.put(
        f"{settings.API_V1_STR}/questions/{question_id}/classify",
        headers=sub_headers,
        json={
            "primary_department_id": psych_dept["id"],
            "confidentiality_level": "SENSITIVE",
            "urgency_level": "ROUTINE",
        },
    )
    assert classify_res.status_code == 200

    # -------------------------------------------------------------------------
    # STEP 6: Cross-Department Security Isolation Verification
    # -------------------------------------------------------------------------
    # Church Dept Head Login
    church_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": church_head_email, "password": church_head_pwd},
    )
    church_token = church_login.json()["access_token"]
    church_headers = {"Authorization": f"Bearer {church_token}"}

    # Church Dept Head tries to view Psychology question
    forbid_cross_view = await client.get(
        f"{settings.API_V1_STR}/questions/{question_id}",
        headers=church_headers,
    )
    assert forbid_cross_view.status_code == 403

    # Church Dept Head tries to assign Psychology question
    forbid_cross_assign = await client.post(
        f"{settings.API_V1_STR}/assignments",
        headers=church_headers,
        json={"question_id": question_id, "expert_id": expert_profile_id, "assignment_method": "MANUAL"},
    )
    assert forbid_cross_assign.status_code == 403

    # -------------------------------------------------------------------------
    # STEP 7: Psychology Dept Head assigns question to Expert
    # -------------------------------------------------------------------------
    head_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": dept_head_email, "password": dept_head_pwd},
    )
    head_token = head_login.json()["access_token"]
    head_headers = {"Authorization": f"Bearer {head_token}"}

    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        headers=head_headers,
        json={"question_id": question_id, "expert_id": expert_profile_id, "assignment_method": "MANUAL"},
    )
    assert assign_res.status_code == 201
    assignment_id = assign_res.json()["id"]

    # -------------------------------------------------------------------------
    # STEP 8: Expert accepts assignment and submits human-written answer
    # -------------------------------------------------------------------------
    # Expert accepts
    accept_res = await client.post(
        f"{settings.API_V1_STR}/assignments/{assignment_id}/respond",
        headers=expert_headers,
        json={"action": "ACCEPT"},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["assignment_status"] == "ACCEPTED"

    # Expert submits answer
    expert_answer_text = "በእግዚአብሔር ጸጋ ሰላም ይሁንላችሁ። ጭንቀት በሕይወት ፈተና ውስጥ ሊገጥመን የሚችል ተፈጥሯዊ ስሜት ቢሆንም፣ በየቀኑ በጸሎት፣ በእረፍትና ከአማካሪ ጋር በመነጋገር ማለፍ ይቻላል።"
    answer_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        headers=expert_headers,
        json={
            "question_id": question_id,
            "answer_text": expert_answer_text,
            "submit_for_review": True,
        },
    )
    assert answer_res.status_code == 201
    answer_data = answer_res.json()
    answer_id = answer_data["id"]
    assert answer_data["answer_status"] == "SUBMITTED_FOR_REVIEW"

    # -------------------------------------------------------------------------
    # STEP 9: Department Head reviews and approves sensitive answer
    # -------------------------------------------------------------------------
    review_res = await client.post(
        f"{settings.API_V1_STR}/reviews/answer/{answer_id}",
        headers=head_headers,
        json={
            "review_decision": "APPROVED",
            "review_comment": "መልሱ ሙሉ በሙሉ ሚዛናዊና አጽናኝ ሆኖ ተገኝቷል።",
        },
    )
    assert review_res.status_code == 201
    assert review_res.json()["review_decision"] == "APPROVED"

    # -------------------------------------------------------------------------
    # STEP 10: Telegram User retrieves approved answer via ticket
    # -------------------------------------------------------------------------
    # Correct Telegram user queries ticket via authenticated bot service
    telegram_query_res = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": telegram_user_id,
        },
    )
    assert telegram_query_res.status_code == 200
    retrieved_data = telegram_query_res.json()
    assert retrieved_data["ticket_number"] == ticket_number
    assert retrieved_data["current_answer"] is not None
    assert retrieved_data["current_answer"]["answer_status"] == "APPROVED"
    assert retrieved_data["current_answer"]["answer_text"] == expert_answer_text

    # SECURITY TEST: Unauthorized Telegram user attempts to access this private ticket
    malicious_telegram_id = "111222333"
    unauthorized_query = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}",
        headers={
            "X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET,
            "X-Telegram-User-Id": malicious_telegram_id,
        },
    )
    assert unauthorized_query.status_code == 403, "Cross-user Telegram data access must be forbidden!"

    # SECURITY TEST: Query param transmission must not be accepted
    query_param_attempt = await client.get(
        f"{settings.API_V1_STR}/questions/ticket/{ticket_number}?telegram_user_id={telegram_user_id}",
    )
    assert query_param_attempt.status_code == 401, "Query param transmission without bot secret must be rejected!"

    # -------------------------------------------------------------------------
    # STEP 11: Security check: User cannot modify own role via /me
    # -------------------------------------------------------------------------
    exploit_role_update = await client.put(
        f"{settings.API_V1_STR}/users/me",
        headers=expert_headers,
        json={"role_names": ["SUPER_ADMIN"]},
    )
    assert exploit_role_update.status_code == 200
    # Verify expert is STILL an expert, not SUPER_ADMIN
    verify_me = await client.get(f"{settings.API_V1_STR}/users/me", headers=expert_headers)
    roles_after = [r["role_name"] for r in verify_me.json()["roles"]]
    assert "SUPER_ADMIN" not in roles_after
    assert "EXPERT" in roles_after

    # -------------------------------------------------------------------------
    # STEP 12: Super Admin deletes Sub Admin 2, but CANNOT delete the only Super Admin
    # -------------------------------------------------------------------------
    delete_sub2 = await client.delete(f"{settings.API_V1_STR}/users/{sub2_id}", headers=sa_headers)
    assert delete_sub2.status_code == 204

    preserved_sub2 = await client.get(f"{settings.API_V1_STR}/users/{sub2_id}", headers=sa_headers)
    assert preserved_sub2.status_code == 200
    assert preserved_sub2.json()["is_active"] is False
    assert preserved_sub2.json()["account_status"] == "DEACTIVATED"
    assert any(role["role_name"] == "SUB_ADMIN" for role in preserved_sub2.json()["roles"])

    delete_sub2_again = await client.delete(f"{settings.API_V1_STR}/users/{sub2_id}", headers=sa_headers)
    assert delete_sub2_again.status_code == 204
    preserved_counts = (
        await db_session.scalar(select(func.count(Question.id)).where(Question.id == preserved_question.id)),
        await db_session.scalar(select(func.count(AIClassification.id)).where(
            AIClassification.question_id == preserved_question.id
        )),
        await db_session.scalar(select(func.count(QuestionMessage.id)).where(
            QuestionMessage.question_id == preserved_question.id
        )),
        await db_session.scalar(select(func.count(Attachment.id)).where(
            Attachment.question_id == preserved_question.id
        )),
    )
    assert preserved_counts == (1, 1, 1, 1)
    assert await db_session.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.entity_id == sub2_id,
            AuditLog.action == "USER_DEACTIVATED",
        )
    ) == 1

    forbid_delete_self = await client.delete(f"{settings.API_V1_STR}/users/{sa_id}", headers=sa_headers)
    assert forbid_delete_self.status_code == 400
