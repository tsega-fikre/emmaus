import pytest
from httpx import AsyncClient
from app.core.config import settings


@pytest.mark.asyncio
async def test_full_expert_assignment_and_answer_lifecycle(client: AsyncClient):
    # 1. Login as Super Admin
    admin_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    admin_token = admin_login.json()["access_token"]

    # 2. Get Psychology department
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    psych_dept = next(d for d in depts if d["name_am"] == "Psychology")

    # 3. Create an Expert user in Psychology department
    expert_payload = {
        "email": "psychologist@church.et",
        "full_name": "ዶ/ር ዓለሙ ተስፋዬ",
        "password": "ExpertPassword2026!",
        "role_names": ["EXPERT"],
        "department_ids": [psych_dept["id"]],
    }
    user_res = await client.post(
        f"{settings.API_V1_STR}/users",
        json=expert_payload,
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert user_res.status_code == 201

    # 4. Get expert profile
    exp_res = await client.get(
        f"{settings.API_V1_STR}/users/experts",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    expert_profile = next(e for e in exp_res.json() if e["user_full_name"] == "ዶ/ር ዓለሙ ተስፋዬ")
    expert_id = expert_profile["id"]

    # 5. Submit question (psychology)
    q_res = await client.post(
        f"{settings.API_V1_STR}/questions",
        json={
            "question_text": "ከፍተኛ የስራ ጭንቀትና እንቅልፍ ማጣት ስሜት እያጋጠመኝ ነው፤ ምን ላድርግ?",
            "question_type": "TEXT",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    q_id = q_res.json()["id"]

    # 6. Assign question to expert
    assign_payload = {
        "question_id": q_id,
        "expert_id": expert_id,
        "assignment_method": "MANUAL",
    }
    assign_res = await client.post(
        f"{settings.API_V1_STR}/assignments",
        json=assign_payload,
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assign_res.status_code == 201
    assign_id = assign_res.json()["id"]

    # 7. Login as Expert
    exp_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": "psychologist@church.et",
            "password": "ExpertPassword2026!",
        },
    )
    exp_token = exp_login.json()["access_token"]

    # 8. Expert accepts assignment
    accept_res = await client.post(
        f"{settings.API_V1_STR}/assignments/{assign_id}/respond",
        json={"action": "ACCEPT"},
        headers={"Authorization": f"Bearer {exp_token}"},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["assignment_status"] == "ACCEPTED"

    # 9. Expert writes draft answer and submits
    answer_payload = {
        "question_id": q_id,
        "answer_text": "የሥራ ጫነቅትን ለማስታገስ በየቀኑ በቂ እረፍት ማድረግ፣ የአተነፋፈስ ልምምድ መስራት ይመከራል።",
        "submit_for_review": True,
    }
    answer_res = await client.post(
        f"{settings.API_V1_STR}/answers",
        json=answer_payload,
        headers={"Authorization": f"Bearer {exp_token}"},
    )
    assert answer_res.status_code == 201
    answer_data = answer_res.json()
    assert answer_data["answer_status"] in ["APPROVED", "SUBMITTED_FOR_REVIEW"]

