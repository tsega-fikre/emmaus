import pytest
from httpx import AsyncClient
from app.core.config import settings
from app.services.assignment_service import assignment_service
from app.db.session import AsyncSession


@pytest.mark.asyncio
async def test_expert_management_lifecycle(client: AsyncClient, db_session: AsyncSession):
    # 1. Login as Super Admin
    admin_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 2. Get Psychology department
    depts_res = await client.get(f"{settings.API_V1_STR}/departments")
    assert depts_res.status_code == 200
    depts = depts_res.json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")
    dept_id = psych_dept["id"]
    spec_ids = [s["id"] for s in psych_dept.get("specializations", [])]
    assert len(spec_ids) > 0

    # 3. Create Expert user
    expert_payload = {
        "email": "dr.kebede@church.et",
        "full_name": "ዶ/ር ከበደ ወልደማርያም",
        "password": "ExpertPassword2026!",
        "role_names": ["EXPERT"],
        "department_ids": [dept_id],
    }
    user_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json=expert_payload,
        headers=headers,
    )
    assert user_res.status_code == 201

    # 4. List experts and get newly created profile
    exp_res = await client.get(f"{settings.API_V1_STR}/users/experts", headers=headers)
    assert exp_res.status_code == 200
    experts = exp_res.json()
    expert = next((e for e in experts if e["user_full_name"] == "ዶ/ር ከበደ ወልደማርያም"), None)
    assert expert is not None
    expert_id = expert["id"]
    assert expert["availability_status"] == "AVAILABLE"
    assert expert["active_assignments_count"] == 0

    # 5. Get detailed expert profile
    detail_res = await client.get(f"{settings.API_V1_STR}/users/experts/{expert_id}", headers=headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["user_full_name"] == "ዶ/ር ከበደ ወልደማርያም"
    assert detail["workload"]["maximum_pending_questions"] == 5
    assert detail["workload"]["active_questions_count"] == 0
    assert detail["workload"]["is_at_capacity"] is False

    # 6. Update expert profile
    update_payload = {
        "professional_title": "ከፍተኛ የስነ-ልቦና አማካሪ (Senior Clinical Psychologist)",
        "qualifications": "PhD in Clinical Psychology, Addis Ababa University",
        "experience": "15 ዓመታት በማማከር አገልግሎት",
        "maximum_pending_questions": 3,
    }
    update_res = await client.put(
        f"{settings.API_V1_STR}/users/experts/{expert_id}",
        json=update_payload,
        headers=headers,
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["professional_title"] == "ከፍተኛ የስነ-ልቦና አማካሪ (Senior Clinical Psychologist)"
    assert updated["maximum_pending_questions"] == 3

    # 7. Verification Workflow: Suspend then Verify
    suspend_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/verify",
        json={"verification_status": "SUSPENDED", "notes": "በጊዜያዊ ግምገማ ምክንያት ታግዷል"},
        headers=headers,
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["verification_status"] == "SUSPENDED"

    verify_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/verify",
        json={"verification_status": "VERIFIED", "notes": "የትምህርት ማስረጃና ፈቃድ ተረጋግጧል"},
        headers=headers,
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verification_status"] == "VERIFIED"

    # Test invalid verification status
    invalid_verify = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/verify",
        json={"verification_status": "INVALID_STATUS"},
        headers=headers,
    )
    assert invalid_verify.status_code == 400

    # 8. Assign specializations to expert
    assign_specs_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/specializations",
        json={"specialization_ids": [spec_ids[0]]},
        headers=headers,
    )
    assert assign_specs_res.status_code == 200
    assigned_specs = assign_specs_res.json()["specializations"]
    assert len(assigned_specs) >= 1
    spec_assignment_id = assigned_specs[0]["id"]

    # 9. Toggle availability status
    avail_res = await client.put(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/availability?status_str=BUSY",
        headers=headers,
    )
    assert avail_res.status_code == 200
    assert avail_res.json()["availability_status"] == "BUSY"

    # Reset availability to AVAILABLE
    await client.put(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/availability?status_str=AVAILABLE",
        headers=headers,
    )

    # 10. Add weekly availability schedule
    schedule_res = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/schedules",
        json={
            "day_of_week": 1,  # ማክሰኞ (Tuesday)
            "start_time": "09:00",
            "end_time": "17:00",
            "is_active": True,
            "notes": "የመደበኛ ምክር ሰዓታት",
        },
        headers=headers,
    )
    assert schedule_res.status_code == 200
    schedule_id = schedule_res.json()["id"]

    # Test invalid day of week
    bad_schedule = await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/schedules",
        json={"day_of_week": 7, "start_time": "09:00", "end_time": "17:00"},
        headers=headers,
    )
    assert bad_schedule.status_code == 400

    # 11. Check workload metrics and summary
    workload_res = await client.get(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/workload",
        headers=headers,
    )
    assert workload_res.status_code == 200
    wl = workload_res.json()
    assert wl["maximum_pending_questions"] == 3
    assert wl["active_questions_count"] == 0
    assert wl["is_at_capacity"] is False

    summary_res = await client.get(
        f"{settings.API_V1_STR}/users/experts/workload-summary",
        headers=headers,
    )
    assert summary_res.status_code == 200
    summaries = summary_res.json()
    assert len(summaries) >= 1

    # 12. Delete schedule
    del_sch_res = await client.delete(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/schedules/{schedule_id}",
        headers=headers,
    )
    assert del_sch_res.status_code == 200

    # 13. Delete specialization
    del_spec_res = await client.delete(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/specializations/{spec_assignment_id}",
        headers=headers,
    )
    assert del_spec_res.status_code == 200


@pytest.mark.asyncio
async def test_expert_workload_capacity_enforcement(client: AsyncClient):
    # 1. Login
    admin_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    admin_token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 2. Get Spiritual Department
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    church_dept = next(d for d in depts if d["name_am"] == "ዕቅበተ እምነት")

    # 3. Create Expert with low capacity cap (cap = 1)
    user_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": "aba.girma@church.et",
            "full_name": "ቆሞስ አባ ግርማ",
            "password": "ExpertPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [church_dept["id"]],
        },
        headers=headers,
    )
    assert user_res.status_code == 201

    # Get expert profile
    exp_res = await client.get(f"{settings.API_V1_STR}/users/experts", headers=headers)
    expert = next(e for e in exp_res.json() if e["user_full_name"] == "ቆሞስ አባ ግርማ")
    expert_id = expert["id"]

    # Verify expert and set cap to 1
    await client.post(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/verify",
        json={"verification_status": "VERIFIED"},
        headers=headers,
    )
    await client.put(
        f"{settings.API_V1_STR}/users/experts/{expert_id}",
        json={"maximum_pending_questions": 1},
        headers=headers,
    )

    # 4. Create question 1 and assign
    q1_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የጾም ህግጋትና ስርዓት እንዴት ነው?", "question_type": "TEXT"},
        headers=headers,
    )
    q1_id = q1_res.json()["id"]

    assign1 = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q1_id, "expert_id": expert_id, "assignment_method": "MANUAL"},
        headers=headers,
    )
    assert assign1.status_code == 201

    # Check workload - should now be at capacity
    wl_res = await client.get(
        f"{settings.API_V1_STR}/users/experts/{expert_id}/workload",
        headers=headers,
    )
    wl = wl_res.json()
    assert wl["active_questions_count"] == 1
    assert wl["maximum_pending_questions"] == 1
    assert wl["is_at_capacity"] is True
    assert wl["utilization_rate"] == 100.0

    # 5. Attempt to assign question 2 to the same expert -> should be rejected because at capacity
    q2_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={"question_text": "የንስሐ አባት እንዴት ይመረጣል?", "question_type": "TEXT"},
        headers=headers,
    )
    q2_id = q2_res.json()["id"]

    assign2 = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json={"question_id": q2_id, "expert_id": expert_id, "assignment_method": "MANUAL"},
        headers=headers,
    )
    assert assign2.status_code == 400
    assert "የሥራ ጫና ከፍተኛው ገደብ" in assign2.json()["detail"]
