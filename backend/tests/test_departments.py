import pytest
from httpx import AsyncClient
from app.core.config import settings

EXPECTED_DEPARTMENTS = [
    "ዕቅበተ እምነት",
    "Psychology",
    "የሕይወት",
]


@pytest.mark.asyncio
async def test_initial_five_departments_exist(client: AsyncClient):
    response = await client.get(f"{settings.API_V1_STR}/departments")
    assert response.status_code == 200
    depts = response.json()
    assert len(depts) == 3

    dept_names = [d["name_am"] for d in depts]
    for expected in EXPECTED_DEPARTMENTS:
        assert expected in dept_names, f"Department '{expected}' is missing!"


@pytest.mark.asyncio
async def test_department_specializations(client: AsyncClient):
    response = await client.get(f"{settings.API_V1_STR}/departments")
    depts = response.json()

    # Find Psychology department
    psych_dept = next((d for d in depts if d["name_am"] == "Psychology"), None)
    assert psych_dept is not None
    assert len(psych_dept["specializations"]) >= 5

    spec_names = [s["name_am"] for s in psych_dept["specializations"]]
    assert "የአእምሮ ጤና" in spec_names
    assert "የምክር አገልግሎት" in spec_names


@pytest.mark.asyncio
async def test_super_admin_can_create_department(client: AsyncClient):
    # Login as Super Admin
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    token = login_res.json()["access_token"]

    # Create new department
    new_dept_payload = {
        "name_am": "የጤናና ማህበራዊ ጉዳዮች",
        "name_en": "Health and Social Affairs",
        "description": "የማህበረሰብ ጤና እና ሰብአዊ ድጋፍ",
    }
    create_res = await client.post(
        f"{settings.API_V1_STR}/departments",
        json=new_dept_payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_res.status_code == 201
    created_data = create_res.json()
    assert created_data["name_am"] == "የጤናና ማህበራዊ ጉዳዮች"

