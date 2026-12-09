import pytest
import uuid
from httpx import AsyncClient
from app.core.config import settings


async def get_token_for_user(client: AsyncClient, email: str, password: str = "TestPassword2026!") -> dict:
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": email, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def get_admin_headers(client: AsyncClient) -> dict:
    return await get_token_for_user(client, settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)


@pytest.mark.asyncio
async def test_bot_management_super_admin_full_lifecycle(client: AsyncClient):
    """
    Super Admin can view, configure, and monitor the Telegram Bot:
    - Get config with masked token
    - Update multilingual messages
    - View and update user-facing topics
    - Protected topic-to-department mapping update
    - Secure token replacement
    - Telemetry and monitoring status
    - Public config endpoint for bot polling
    """
    admin_headers = await get_admin_headers(client)

    # 1. GET /bot-management/config
    cfg_res = await client.get(f"{settings.API_V1_STR}/bot-management/config", headers=admin_headers)
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert "bot_name" in cfg
    assert "masked_token" in cfg
    # Never exposes full raw token
    assert "*" in cfg["masked_token"] or "(ያልተዋቀረ" in cfg["masked_token"]

    # 2. PUT /bot-management/config with multilingual messages
    update_res = await client.put(
        f"{settings.API_V1_STR}/bot-management/config",
        json={
            "bot_name": "ኤማሁስ ይፋዊ ቦት",
            "maintenance_mode": False,
            "welcome_message": {
                "am": "እንኳን ወደ ኤማሁስ ይፋዊ የጥያቄ መድረክ በደህና መጡ!",
                "en": "Welcome to Emmaus Official Q&A Platform!",
                "om": "Baga gara waltajjii ifaa Emmaahuusitti nagaan dhuftan!",
            },
            "about_text": {
                "am": "ስለ ኤማሁስ የተዘጋጀ አዲስ ማብራሪያ",
                "en": "Updated about text for Emmaus platform",
                "om": "Ibsa haaraa waa'ee waltajjii Emmaahuus",
            },
        },
        headers=admin_headers,
    )
    assert update_res.status_code == 200
    up_cfg = update_res.json()
    assert up_cfg["bot_name"] == "ኤማሁስ ይፋዊ ቦት"
    assert up_cfg["welcome_message"]["en"] == "Welcome to Emmaus Official Q&A Platform!"

    # 3. GET /bot-management/topics
    top_res = await client.get(f"{settings.API_V1_STR}/bot-management/topics", headers=admin_headers)
    assert top_res.status_code == 200
    topics_data = top_res.json()["topics"]
    assert len(topics_data) == 6
    faith_topic = next(t for t in topics_data if t["code"] == "faith_biblical")
    assert faith_topic["target_department_name"] == "የቤተክርስቲያንና መንፈሳዊ ጉዳዮች"

    # 4. PUT /bot-management/topics (ordinary update of display labels)
    topics_copy = [dict(t) for t in topics_data]
    topics_copy[0]["labels"]["en"] = "✝️ Biblical Studies and Christian Faith"
    put_top_res = await client.put(
        f"{settings.API_V1_STR}/bot-management/topics",
        json={"topics": topics_copy},
        headers=admin_headers,
    )
    assert put_top_res.status_code == 200
    new_topics = put_top_res.json()["topics"]
    assert new_topics[0]["labels"]["en"] == "✝️ Biblical Studies and Christian Faith"

    # 5. Requirement 4 safety check: Silent department mapping change in ordinary update MUST BE REJECTED (400)
    rogue_topics = [dict(t) for t in topics_data]
    rogue_topics[0]["target_department_name"] = "Psychology"  # Attempt to alter mapping silently
    rogue_res = await client.put(
        f"{settings.API_V1_STR}/bot-management/topics",
        json={"topics": rogue_topics},
        headers=admin_headers,
    )
    assert rogue_res.status_code == 400
    assert "የዘርፍ ድልድልን" in rogue_res.json()["detail"]

    # 6. Protected mapping update: PUT /bot-management/topics/mapping
    # Without confirmation -> 400
    unconf_res = await client.put(
        f"{settings.API_V1_STR}/bot-management/topics/mapping",
        json={
            "topic_code": "other_questions",
            "new_target_department_name": "የሕይወት ምክር",
            "confirm_mapping_change": False,
            "reason": "የይዘት ማስተካከያ",
        },
        headers=admin_headers,
    )
    assert unconf_res.status_code == 400

    # With confirmation -> 200
    first_topic_code = topics_data[0]["code"]
    conf_res = await client.put(
        f"{settings.API_V1_STR}/bot-management/topics/mapping",
        json={
            "topic_code": first_topic_code,
            "new_target_department_name": "የሕይወት",
            "confirm_mapping_change": True,
            "reason": "ልዩ ድልድል ማስተካከያ በሊቃውንት ውሳኔ",
        },
        headers=admin_headers,
    )
    assert conf_res.status_code == 200
    updated_topic = next(t for t in conf_res.json()["topics"] if t["code"] == first_topic_code)
    assert updated_topic["target_department_name"] == "የሕይወት"

    # Revert other_questions mapping back to "ሌሎች ጉዳዮች"
    await client.put(
        f"{settings.API_V1_STR}/bot-management/topics/mapping",
        json={
            "topic_code": "other_questions",
            "new_target_department_name": "ሌሎች ጉዳዮች",
            "confirm_mapping_change": True,
            "reason": "ወደ ቀደመው ዘርፍ መመለስ",
        },
        headers=admin_headers,
    )

    # 7. Secure Token Replacement
    # Invalid token format -> 400
    bad_token_res = await client.post(
        f"{settings.API_V1_STR}/bot-management/token",
        json={"new_token": "not-a-token"},
        headers=admin_headers,
    )
    assert bad_token_res.status_code == 400

    # Valid token format -> 200, masked returned, restart indicated
    good_token_res = await client.post(
        f"{settings.API_V1_STR}/bot-management/token",
        json={"new_token": "9291247236:AAFl9_TestTokenFormatSecure123456789"},
        headers=admin_headers,
    )
    assert good_token_res.status_code == 200
    tok_data = good_token_res.json()
    assert tok_data["success"] is True
    assert tok_data["restart_required"] is True
    assert "*" in tok_data["masked_token"]
    assert "AAFl9_TestTokenFormatSecure123456789" not in tok_data["masked_token"]

    # 8. GET /bot-management/status
    stat_res = await client.get(f"{settings.API_V1_STR}/bot-management/status", headers=admin_headers)
    assert stat_res.status_code == 200
    stat = stat_res.json()
    assert stat["connection_status"] in ["CONNECTED", "MAINTENANCE"]
    assert stat["polling_status"] == "ACTIVE"
    assert "registered_users" in stat
    assert "total_questions_received" in stat
    assert "delivery_failures" in stat
    assert "bot_info" in stat

    # 9. GET /bot-management/public-config (accessed by bot without auth)
    pub_res = await client.get(f"{settings.API_V1_STR}/bot-management/public-config")
    assert pub_res.status_code == 200
    pub_data = pub_res.json()
    assert "welcome_message" in pub_data
    assert "topics" in pub_data

    # 10. Audit logging verification: Check that secret tokens are never in audit logs
    audit_res = await client.get(f"{settings.API_V1_STR}/audit", headers=admin_headers)
    assert audit_res.status_code == 200
    logs = audit_res.json()
    bot_logs = [log for log in logs if "BOT_" in log["action"]]
    assert len(bot_logs) >= 3
    # Verify no log contains the raw secret
    for log in bot_logs:
        log_str = str(log)
        assert "AAFl9_TestTokenFormatSecure123456789" not in log_str


@pytest.mark.asyncio
async def test_bot_management_unauthorized_roles_rejected(client: AsyncClient):
    """
    Access Control Verification:
    Only SUPER_ADMIN can access or modify bot configuration.
    SUB_ADMIN, DEPARTMENT_HEAD, EXPERT, and QUESTION_SENDER MUST receive 403 Forbidden.
    """
    admin_headers = await get_admin_headers(client)
    uid = str(uuid.uuid4())[:8]
    depts = (await client.get(f"{settings.API_V1_STR}/departments")).json()
    dept_id = depts[0]["id"]

    # 1. Create Sub Admin
    sub_email = f"sub_bot_test_{uid}@church.et"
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

    # 2. Create Department Head
    head_email = f"head_bot_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": head_email,
            "full_name": f"ዘርፍ ኃላፊ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["DEPARTMENT_HEAD"],
            "department_ids": [dept_id],
        },
        headers=admin_headers,
    )
    head_headers = await get_token_for_user(client, head_email)

    # 3. Create Expert
    exp_email = f"exp_bot_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": exp_email,
            "full_name": f"ባለሙያ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["EXPERT"],
            "department_ids": [dept_id],
        },
        headers=admin_headers,
    )
    exp_headers = await get_token_for_user(client, exp_email)

    # 4. Create Question Sender
    sender_email = f"sender_bot_test_{uid}@church.et"
    await client.post(
        f"{settings.API_V1_STR}/users",
        json={
            "email": sender_email,
            "full_name": f"ጠያቂ {uid}",
            "password": "TestPassword2026!",
            "role_names": ["QUESTION_SENDER"],
        },
        headers=admin_headers,
    )
    sender_headers = await get_token_for_user(client, sender_email)

    test_headers_list = [
        ("SUB_ADMIN", sub_headers),
        ("DEPARTMENT_HEAD", head_headers),
        ("EXPERT", exp_headers),
        ("QUESTION_SENDER", sender_headers),
    ]

    for role_name, headers in test_headers_list:
        # GET /config -> 403
        r1 = await client.get(f"{settings.API_V1_STR}/bot-management/config", headers=headers)
        assert r1.status_code == 403, f"{role_name} should be rejected from GET /bot-management/config"

        # PUT /config -> 403
        r2 = await client.put(
            f"{settings.API_V1_STR}/bot-management/config",
            json={"bot_name": "Tampered"},
            headers=headers,
        )
        assert r2.status_code == 403, f"{role_name} should be rejected from PUT /bot-management/config"

        # GET /topics -> 403
        r3 = await client.get(f"{settings.API_V1_STR}/bot-management/topics", headers=headers)
        assert r3.status_code == 403, f"{role_name} should be rejected from GET /bot-management/topics"

        # PUT /topics -> 403
        r4 = await client.put(
            f"{settings.API_V1_STR}/bot-management/topics",
            json={"topics": []},
            headers=headers,
        )
        assert r4.status_code == 403, f"{role_name} should be rejected from PUT /bot-management/topics"

        # POST /token -> 403
        r5 = await client.post(
            f"{settings.API_V1_STR}/bot-management/token",
            json={"new_token": "123:abc"},
            headers=headers,
        )
        assert r5.status_code == 403, f"{role_name} should be rejected from POST /bot-management/token"

        # GET /status -> 403
        r6 = await client.get(f"{settings.API_V1_STR}/bot-management/status", headers=headers)
        assert r6.status_code == 403, f"{role_name} should be rejected from GET /bot-management/status"

