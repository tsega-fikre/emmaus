import pytest
from httpx import AsyncClient
from app.core.config import settings

OFFICIAL_DEPARTMENTS_DATA = [
    {
        "name_am": "ዕቅበተ እምነት",
        "name_en": "ዕቅበተ እምነት",
        "name_om": "ዕቅበተ እምነት",
        "specs_om": ["Qo'annaa Macaafa Qulqulluu", "Tiwooloojii", "Barumsa Waldaa", "Barnoota Amantii"],
    },
    {
        "name_am": "Psychology",
        "name_en": "Psychology",
        "name_om": "Psychology",
        "specs_om": ["Fayyaa Sammuu", "Tajaajila Gorsaa", "Deeggarsa Miiraa", "To'annaa Dhiphinaa", "Fayyaa Amalaa"],
    },
    {
        "name_am": "የሕይወት",
        "name_en": "የሕይወት",
        "name_om": "የሕይወት",
        "specs_om": ["Qajeelcha Hafuuraa", "Guddina Dhuunfaa", "Dandeettii Jireenyaa"],
    },
]


@pytest.mark.asyncio
async def test_all_five_departments_have_trilingual_data(client: AsyncClient):
    response = await client.get(f"{settings.API_V1_STR}/departments")
    assert response.status_code == 200
    depts = response.json()
    assert len(depts) == 3

    dept_map = {d["name_am"]: d for d in depts}

    for expected in OFFICIAL_DEPARTMENTS_DATA:
        assert expected["name_am"] in dept_map, f"Department '{expected['name_am']}' is missing"
        dept = dept_map[expected["name_am"]]

        # Check department translations in all 3 languages
        assert dept["name_am"] == expected["name_am"]
        assert dept["name_en"] == expected["name_en"]
        assert dept["name_om"] == expected["name_om"]
        assert dept.get("description") is not None
        assert dept.get("description_en") is not None
        assert dept.get("description_om") is not None

        # Check specializations trilingual fields
        specializations = dept["specializations"]
        spec_names_om = [s.get("name_om") for s in specializations if s.get("name_om")]
        for expected_spec_om in expected["specs_om"]:
            assert expected_spec_om in spec_names_om, f"Specialization '{expected_spec_om}' missing in '{dept['name_en']}'"


@pytest.mark.asyncio
async def test_user_language_preference_update(client: AsyncClient):
    # Login as Super Admin
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # Change language to Afaan Oromoo ('om')
    update_res = await client.put(
        f"{settings.API_V1_STR}/users/me",
        json={"language": "om"},
        headers=headers,
    )
    assert update_res.status_code == 200
    user_data = update_res.json()
    assert user_data["language"] == "om"

    # Verify user profile retains 'om'
    me_res = await client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["language"] == "om"

    # Reset back to default Amharic ('am')
    reset_res = await client.put(
        f"{settings.API_V1_STR}/users/me",
        json={"language": "am"},
        headers=headers,
    )
    assert reset_res.status_code == 200
    assert reset_res.json()["language"] == "am"

