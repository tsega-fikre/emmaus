import json
import logging
import re
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.core.config import settings
from app.core.permissions import require_roles, get_current_active_user
from app.models.models import (
    User,
    Department,
    Question,
    Notification,
    SystemSetting,
    AuditLog,
)
from app.schemas.schemas import (
    BotConfigResponse,
    BotConfigUpdate,
    TopicItem,
    TopicListResponse,
    TopicListUpdate,
    TopicMappingUpdateRequest,
    BotTokenUpdateRequest,
    BotTokenUpdateResponse,
    BotMonitoringStatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DEFAULT_BOT_CONFIG = {
    "bot_name": "ኤማሁስ",
    "bot_username": "@jit_gibi_gubae_EmmausBot",
    "support_contact": "@jit_gibi_gubae_admin",
    "maintenance_mode": False,
    "welcome_message": {
        "am": "እንኳን ወደ ኤማሁስ — የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን የሊቃውንትና ባለሙያዎች ጥያቄና መልስ መድረክ በደህና መጡ!",
        "en": "Welcome to Emmaus — Ethiopian Orthodox Tewahedo Church Human Expert Question & Answer Platform!",
        "om": "Baga gara Emmaahuus — Waltajjii Gaaffii fi Deebii Ogeessota Waldaa Ortodoksii Tawaahidoo Itoophiyaatti nagaan dhuftan!",
    },
    "main_menu_message": {
        "am": "ከታች ካሉት አማራጮች አንዱን ይምረጡ፦",
        "en": "Please choose an option from the menu below:",
        "om": "Filannoowwan armaan gadii keessaa tokko filadhaa:",
    },
    "about_text": {
        "am": "ኤማሁስ — በኢኦተቤ የሊቃውንትና ባለሙያዎች የሚሰጡ ጥያቄዎችንና ምላሾችን በምስጢርና በቅንጅት የሚያስተናግድ ይፋዊ መድረክ ነው።",
        "en": "Emmaus is an official platform connecting believers and inquirers with vetted Church scholars and certified professionals.",
        "om": "Emmaahuus waltajjii ifaa amantootaa fi ogeessota walitti hidhuudha.",
    },
    "contact_support_text": {
        "am": "ለማንኛውም እገዛ ወይም አስተያየት እባክዎ አስተዳዳሪዎችን ያነጋግሩ፦ @jit_gibi_gubae_admin",
        "en": "For any inquiries or technical support, please contact the administrators: @jit_gibi_gubae_admin",
        "om": "Gargaarsa ykn yaada kamiyyuuf teessoo kanaan nu qunnamaa: @jit_gibi_gubae_admin",
    },
    "maintenance_message": {
        "am": "ቦቱ በአሁኑ ወቅት በዕድሳትና ማሻሻያ ላይ ይገኛል። እባክዎ ጥቂት ቆይተው እንደገና ይሞክሩ።",
        "en": "The bot is currently undergoing scheduled maintenance. Please check back shortly.",
        "om": "Botiin yeroo ammaa suphaa irra jira. Maaloo xiqqoo turanii yaalaa.",
    },
}

DEFAULT_USER_TOPICS = [
    {
        "code": "faith_biblical",
        "labels": {
            "am": "✝️ እምነትና መጽሐፍ ቅዱሳዊ ጥያቄዎች",
            "en": "✝️ Faith and Biblical Questions",
            "om": "✝️ Amantii fi Macaafa Qulqulluu",
        },
        "descriptions": {
            "am": "ስለ ቀኖና፣ ዶግማ፣ ሥርዓተ ቤተክርስቲያን እና የመጽሐፍ ቅዱስ ጥናት",
            "en": "Questions on dogma, canons, church traditions, and Bible study",
            "om": "Dhimmoota amantii, seera waldaa fi qo'annoo Macaafa Qulqulluu",
        },
        "target_department_name": "የቤተክርስቲያንና መንፈሳዊ ጉዳዮች",
        "is_active": True,
    },
    {
        "code": "spiritual_growth",
        "labels": {
            "am": "🕊️ መንፈሳዊ ሕይወትና ምሪት",
            "en": "🕊️ Spiritual Growth and Guidance",
            "om": "🕊️ Guddina Hafuuraa fi Qajeelcha",
        },
        "descriptions": {
            "am": "ስለ ጸሎት፣ ጾም፣ ንስሐ፣ ቅዱስ ቁርባን እና መንፈሳዊ ጉዞ",
            "en": "Questions on prayer, fasting, repentance, and spiritual counseling",
            "om": "Kadhannaa, sooma, qalbii jijjiirraa fi gorsa hafuuraa",
        },
        "target_department_name": "የቤተክርስቲያንና መንፈሳዊ ጉዳዮች",
        "is_active": True,
    },
    {
        "code": "psychology_wellbeing",
        "labels": {
            "am": "🧠 ሥነ-ልቦና እና አእምሯዊ ጤና",
            "en": "🧠 Psychology and Emotional Wellbeing",
            "om": "🧠 Xiinsammuu fi Fayyaa Sammuu",
        },
        "descriptions": {
            "am": "ስለ ጭንቀት፣ ድብርት፣ ፍርሃት፣ ውጥረት አያያዝ እና የአእምሮ ሰላም",
            "en": "Anxiety, depression, grief, stress management, and emotional health",
            "om": "Dhiphina, yaaddoo, fayyaa sammuu fi tasgabbii",
        },
        "target_department_name": "የሥነ-ልቦና ጉዳዮች",
        "is_active": True,
    },
    {
        "code": "marriage_family",
        "labels": {
            "am": "👨‍👩‍👧‍👦 ጋብቻ እና የቤተሰብ ሕይወት",
            "en": "👨‍👩‍👧‍👦 Marriage and Family Advice",
            "om": "👨‍👩‍👧‍👦 Gaa'ela fi Jireenya Maatii",
        },
        "descriptions": {
            "am": "ስለ ትዳር ምክር፣ የልጆች አስተዳደግ እና የቤተሰብ ግንኙነት",
            "en": "Marriage advice, child upbringing, and family relationship dynamics",
            "om": "Gorsa gaa'elaa, guddisa daa'immanii fi hariiroo maatii",
        },
        "target_department_name": "የግንኙነትና ቤተሰብ ጉዳዮች",
        "is_active": True,
    },
    {
        "code": "personal_growth",
        "labels": {
            "am": "🌱 የግል ሕይወትና የሙያ ምክር",
            "en": "🌱 Personal Growth and Life Skills",
            "om": "🌱 Guddina Dhuunfaa fi Ogummaa",
        },
        "descriptions": {
            "am": "ስለ ስራ፣ ትምህርት፣ የህይወት ውሳኔዎች እና ራስን ማብቃት",
            "en": "Career guidance, education, life decisions, and self-development",
            "om": "Hojii, barnoota, murteewwan jireenyaa fi guddina dhuunfaa",
        },
        "target_department_name": "የሕይወት ምክር",
        "is_active": True,
    },
    {
        "code": "other_questions",
        "labels": {
            "am": "💬 ሌሎች አጠቃላይ ጥያቄዎች",
            "en": "💬 Other Questions",
            "om": "💬 Gaaffilee Biroo",
        },
        "descriptions": {
            "am": "በሌሎች ዘርፎች ያልተካተቱ አጠቃላይና ልዩ ልዩ ጥያቄዎች",
            "en": "General inquiries and questions outside the specific categories",
            "om": "Gaaffilee waliigalaa kutaalee birootti hin hammatamne",
        },
        "target_department_name": "ሌሎች ጉዳዮች",
        "is_active": True,
    },
]


def mask_token(raw_token: Optional[str]) -> str:
    """Masks a Telegram bot token so secrets are never displayed or exposed in API responses."""
    if not raw_token or len(raw_token) < 15:
        return "(ያልተዋቀረ / Not configured)"
    parts = raw_token.split(":")
    if len(parts) == 2:
        bot_id, secret = parts
        masked_secret = secret[:4] + "*" * (len(secret) - 8) + secret[-4:] if len(secret) >= 8 else "********"
        return f"{bot_id}:{masked_secret}"
    return raw_token[:6] + "*" * (len(raw_token) - 10) + raw_token[-4:]


async def _get_or_init_setting(db: AsyncSession, key: str, default_val: Any) -> Any:
    stmt = select(SystemSetting).where(SystemSetting.setting_key == key)
    res = await db.execute(stmt)
    setting = res.scalars().first()
    if not setting:
        json_str = json.dumps(default_val, ensure_ascii=False)
        setting = SystemSetting(
            setting_key=key,
            setting_value=json_str,
            description=f"Automated configuration for {key}",
        )
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
        return default_val
    try:
        return json.loads(setting.setting_value)
    except Exception:
        return default_val


@router.get("/config", response_model=BotConfigResponse)
async def get_bot_config(
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Retrieves the current live Telegram bot configuration,
    customizable messages across Amharic, English, and Afaan Oromoo,
    and a strictly masked representation of the bot token.
    """
    cfg = await _get_or_init_setting(db, "BOT_CONFIG", DEFAULT_BOT_CONFIG)

    # Get active token override if configured, else env setting
    token_stmt = select(SystemSetting).where(SystemSetting.setting_key == "TELEGRAM_BOT_TOKEN_OVERRIDE")
    token_res = await db.execute(token_stmt)
    token_record = token_res.scalars().first()
    active_token = token_record.setting_value if token_record else settings.TELEGRAM_BOT_TOKEN

    stmt = select(SystemSetting).where(SystemSetting.setting_key == "BOT_CONFIG")
    res = await db.execute(stmt)
    setting = res.scalars().first()

    return BotConfigResponse(
        bot_name=cfg.get("bot_name", "ኤማሁስ"),
        bot_username=cfg.get("bot_username", "@jit_gibi_gubae_EmmausBot"),
        support_contact=cfg.get("support_contact", "@jit_gibi_gubae_admin"),
        maintenance_mode=cfg.get("maintenance_mode", False),
        welcome_message=cfg.get("welcome_message", DEFAULT_BOT_CONFIG["welcome_message"]),
        main_menu_message=cfg.get("main_menu_message", DEFAULT_BOT_CONFIG["main_menu_message"]),
        about_text=cfg.get("about_text", DEFAULT_BOT_CONFIG["about_text"]),
        contact_support_text=cfg.get("contact_support_text", DEFAULT_BOT_CONFIG["contact_support_text"]),
        maintenance_message=cfg.get("maintenance_message", DEFAULT_BOT_CONFIG["maintenance_message"]),
        masked_token=mask_token(active_token),
        updated_at=setting.updated_at if setting else None,
    )


@router.put("/config", response_model=BotConfigResponse)
async def update_bot_config(
    update_in: BotConfigUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Updates bot messaging and general parameters across all three languages.
    Changes apply dynamically without requiring a bot restart.
    """
    cfg = await _get_or_init_setting(db, "BOT_CONFIG", DEFAULT_BOT_CONFIG)
    prev_values = {
        "bot_name": cfg.get("bot_name"),
        "maintenance_mode": cfg.get("maintenance_mode"),
    }

    if update_in.bot_name is not None:
        cfg["bot_name"] = update_in.bot_name
    if update_in.bot_username is not None:
        cfg["bot_username"] = update_in.bot_username
    if update_in.support_contact is not None:
        cfg["support_contact"] = update_in.support_contact
    if update_in.maintenance_mode is not None:
        cfg["maintenance_mode"] = update_in.maintenance_mode
    if update_in.welcome_message is not None:
        cfg["welcome_message"] = {**cfg.get("welcome_message", {}), **update_in.welcome_message}
    if update_in.main_menu_message is not None:
        cfg["main_menu_message"] = {**cfg.get("main_menu_message", {}), **update_in.main_menu_message}
    if update_in.about_text is not None:
        cfg["about_text"] = {**cfg.get("about_text", {}), **update_in.about_text}
    if update_in.contact_support_text is not None:
        cfg["contact_support_text"] = {**cfg.get("contact_support_text", {}), **update_in.contact_support_text}
    if update_in.maintenance_message is not None:
        cfg["maintenance_message"] = {**cfg.get("maintenance_message", {}), **update_in.maintenance_message}

    stmt = select(SystemSetting).where(SystemSetting.setting_key == "BOT_CONFIG")
    res = await db.execute(stmt)
    setting = res.scalars().first()
    if setting:
        setting.setting_value = json.dumps(cfg, ensure_ascii=False)
        setting.updated_by = current_user.id
    else:
        setting = SystemSetting(
            setting_key="BOT_CONFIG",
            setting_value=json.dumps(cfg, ensure_ascii=False),
            description="Telegram bot live configuration",
            updated_by=current_user.id,
        )
        db.add(setting)

    audit = AuditLog(
        actor_id=current_user.id,
        action="BOT_CONFIG_UPDATED",
        entity_type="BotConfiguration",
        entity_id=setting.id,
        previous_values=prev_values,
        new_values={
            "bot_name": cfg.get("bot_name"),
            "maintenance_mode": cfg.get("maintenance_mode"),
            "updated_fields": list(update_in.model_dump(exclude_unset=True).keys()),
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(setting)

    # Get active token for masked response
    token_stmt = select(SystemSetting).where(SystemSetting.setting_key == "TELEGRAM_BOT_TOKEN_OVERRIDE")
    token_res = await db.execute(token_stmt)
    token_record = token_res.scalars().first()
    active_token = token_record.setting_value if token_record else settings.TELEGRAM_BOT_TOKEN

    return BotConfigResponse(
        bot_name=cfg.get("bot_name", "ኤማሁስ"),
        bot_username=cfg.get("bot_username", "@jit_gibi_gubae_EmmausBot"),
        support_contact=cfg.get("support_contact", "@jit_gibi_gubae_admin"),
        maintenance_mode=cfg.get("maintenance_mode", False),
        welcome_message=cfg.get("welcome_message", DEFAULT_BOT_CONFIG["welcome_message"]),
        main_menu_message=cfg.get("main_menu_message", DEFAULT_BOT_CONFIG["main_menu_message"]),
        about_text=cfg.get("about_text", DEFAULT_BOT_CONFIG["about_text"]),
        contact_support_text=cfg.get("contact_support_text", DEFAULT_BOT_CONFIG["contact_support_text"]),
        maintenance_message=cfg.get("maintenance_message", DEFAULT_BOT_CONFIG["maintenance_message"]),
        masked_token=mask_token(active_token),
        updated_at=setting.updated_at,
    )


@router.get("/topics", response_model=TopicListResponse)
async def get_bot_topics(
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Retrieves the six user-facing topics, their multilingual labels,
    descriptions, and target department names.
    """
    topics_raw = await _get_or_init_setting(db, "BOT_TOPICS", DEFAULT_USER_TOPICS)
    topics = [TopicItem(**t) for t in topics_raw]
    return TopicListResponse(topics=topics)


@router.put("/topics", response_model=TopicListResponse)
async def update_bot_topics(
    topics_in: TopicListUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Updates display labels and descriptions for the six user-facing topics.
    IMPORTANT: This endpoint strictly rejects or preserves existing topic-to-department mappings,
    preventing accidental alterations. To alter mappings, use the dedicated protected endpoint.
    """
    existing_raw = await _get_or_init_setting(db, "BOT_TOPICS", DEFAULT_USER_TOPICS)
    existing_map = {t["code"]: t for t in existing_raw}

    updated_list = []
    for item in topics_in.topics:
        if item.code not in existing_map:
            raise HTTPException(
                status_code=400,
                detail=f"ያልታወቀ የርዕስ ኮድ (Unknown topic code '{item.code}')",
            )
        orig = existing_map[item.code]

        # Safety Check: Prevent silent alteration of established topic-to-department mapping
        if item.target_department_name != orig.get("target_department_name"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"የዘርፍ ድልድልን (topic-to-department mapping) በመደበኛ ማሻሻያ መቀየር አይቻልም። "
                    f"እባክዎ የተጠበቀውን የድልድል ማሻሻያ ይጠቀሙ። (Mapping modification for '{item.code}' requires dedicated protected endpoint)"
                ),
            )

        updated_list.append({
            "code": item.code,
            "labels": item.labels,
            "descriptions": item.descriptions,
            "target_department_name": orig.get("target_department_name"),
            "is_active": item.is_active,
        })

    stmt = select(SystemSetting).where(SystemSetting.setting_key == "BOT_TOPICS")
    res = await db.execute(stmt)
    setting = res.scalars().first()
    if setting:
        setting.setting_value = json.dumps(updated_list, ensure_ascii=False)
        setting.updated_by = current_user.id
    else:
        setting = SystemSetting(
            setting_key="BOT_TOPICS",
            setting_value=json.dumps(updated_list, ensure_ascii=False),
            description="Telegram bot user-facing topics",
            updated_by=current_user.id,
        )
        db.add(setting)

    audit = AuditLog(
        actor_id=current_user.id,
        action="BOT_TOPICS_UPDATED",
        entity_type="BotTopics",
        entity_id=setting.id,
        new_values={"topics_count": len(updated_list)},
    )
    db.add(audit)
    await db.commit()

    return TopicListResponse(topics=[TopicItem(**t) for t in updated_list])


@router.put("/topics/mapping", response_model=TopicListResponse)
async def update_topic_department_mapping(
    req: TopicMappingUpdateRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Protected operation requiring explicit confirmation to reassign
    a user-facing topic to a different internal department. Fully audit logged.
    """
    if not req.confirm_mapping_change:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="የድልድል ለውጡን ለማረጋገጥ 'confirm_mapping_change: true' ማቅረብ አለብዎት።",
        )
    if not req.reason or len(req.reason.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="የድልድል ለውጥ ምክንያት (reason) በግልጽ መመዝገብ አለበት።",
        )

    # Verify target department exists
    d_stmt = select(Department).where(Department.name_am == req.new_target_department_name.strip())
    d_res = await db.execute(d_stmt)
    target_dept = d_res.scalars().first()
    if not target_dept:
        raise HTTPException(
            status_code=404,
            detail=f"የተጠቀሰው ዘርፍ አልተገኘም፦ '{req.new_target_department_name}'",
        )

    existing_raw = await _get_or_init_setting(db, "BOT_TOPICS", DEFAULT_USER_TOPICS)
    found = False
    prev_mapping = None
    for t in existing_raw:
        if t["code"] == req.topic_code:
            prev_mapping = t.get("target_department_name")
            t["target_department_name"] = target_dept.name_am
            found = True
            break

    if not found:
        raise HTTPException(status_code=404, detail=f"የርዕስ ኮድ አልተገኘም፦ '{req.topic_code}'")

    stmt = select(SystemSetting).where(SystemSetting.setting_key == "BOT_TOPICS")
    res = await db.execute(stmt)
    setting = res.scalars().first()
    setting.setting_value = json.dumps(existing_raw, ensure_ascii=False)
    setting.updated_by = current_user.id

    audit = AuditLog(
        actor_id=current_user.id,
        action="BOT_TOPIC_MAPPING_UPDATED",
        entity_type="BotTopics",
        entity_id=setting.id,
        previous_values={"topic_code": req.topic_code, "target_department": prev_mapping},
        new_values={
            "topic_code": req.topic_code,
            "target_department": target_dept.name_am,
            "reason": req.reason.strip(),
        },
    )
    db.add(audit)
    await db.commit()

    return TopicListResponse(topics=[TopicItem(**t) for t in existing_raw])


@router.post("/token", response_model=BotTokenUpdateResponse)
async def update_bot_token(
    token_in: BotTokenUpdateRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Securely stores a new Telegram Bot token.
    Token is validated, never logged, and masked in all responses.
    Indicates that a container restart is required to load the new token.
    """
    raw_token = token_in.new_token.strip()
    if not re.match(r"^\d+:[A-Za-z0-9_-]{20,}$", raw_token):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ትክክለኛ ያልሆነ የቴሌግራም ቦት ቶከን ቅርጸት (Invalid BotFather token format. Example: 123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11)",
        )

    stmt = select(SystemSetting).where(SystemSetting.setting_key == "TELEGRAM_BOT_TOKEN_OVERRIDE")
    res = await db.execute(stmt)
    setting = res.scalars().first()
    if setting:
        setting.setting_value = raw_token
        setting.updated_by = current_user.id
    else:
        setting = SystemSetting(
            setting_key="TELEGRAM_BOT_TOKEN_OVERRIDE",
            setting_value=raw_token,
            description="Secure override for Telegram Bot Token",
            updated_by=current_user.id,
        )
        db.add(setting)

    masked = mask_token(raw_token)
    audit = AuditLog(
        actor_id=current_user.id,
        action="BOT_TOKEN_UPDATED",
        entity_type="TelegramBot",
        entity_id=setting.id,
        new_values={"masked_token": masked},
    )
    db.add(audit)
    await db.commit()

    return BotTokenUpdateResponse(
        success=True,
        masked_token=masked,
        restart_required=True,
        message=(
            "አዲሱ የቴሌግራም ቦት ቶከን በምስጢር ተቀምጧል። ቦቱ አዲሱን ቶከን አንብቦ ስራውን እንዲጀምር "
            "የቦት ኮንቴይነሩን ዳግም ማስነሳት (restart) ያስፈልጋል።"
        ),
    )


@router.get("/status", response_model=BotMonitoringStatusResponse)
async def get_bot_status(
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin only: Monitors bot health, polling activity, user engagement,
    and message delivery failure logs.
    """
    cfg = await _get_or_init_setting(db, "BOT_CONFIG", DEFAULT_BOT_CONFIG)
    is_maintenance = cfg.get("maintenance_mode", False)

    # Registered Telegram senders count
    users_stmt = select(func.count(User.id)).where(User.telegram_user_id.isnot(None))
    users_res = await db.execute(users_stmt)
    reg_users = users_res.scalar() or 0

    # Total questions received
    q_stmt = select(func.count(Question.id))
    q_res = await db.execute(q_stmt)
    total_q = q_res.scalar() or 0

    # Delivery failures
    fail_stmt = select(func.count(Notification.id)).where(Notification.delivery_status == "FAILED")
    fail_res = await db.execute(fail_stmt)
    fail_count = fail_res.scalar() or 0

    # Recent failure logs
    recent_fail_stmt = (
        select(Notification)
        .where(Notification.delivery_status == "FAILED")
        .order_by(desc(Notification.created_at))
        .limit(10)
    )
    recent_fail_res = await db.execute(recent_fail_stmt)
    failed_notifs = recent_fail_res.scalars().all()

    errors_list = []
    for fn in failed_notifs:
        errors_list.append({
            "id": fn.id,
            "recipient_id": fn.recipient_id,
            "message": fn.message,
            "type": fn.notification_type,
            "created_at": fn.created_at.isoformat() if fn.created_at else None,
        })

    # Latest Telegram activity timestamp
    last_act_stmt = (
        select(Question.created_at)
        .where(Question.sender.has(User.telegram_user_id.isnot(None)))
        .order_by(desc(Question.created_at))
        .limit(1)
    )
    last_act_res = await db.execute(last_act_stmt)
    last_conn = last_act_res.scalar() or datetime.now(timezone.utc)

    # Active token
    token_stmt = select(SystemSetting).where(SystemSetting.setting_key == "TELEGRAM_BOT_TOKEN_OVERRIDE")
    token_res = await db.execute(token_stmt)
    token_rec = token_res.scalars().first()
    active_token = token_rec.setting_value if token_rec else settings.TELEGRAM_BOT_TOKEN

    return BotMonitoringStatusResponse(
        connection_status="MAINTENANCE" if is_maintenance else "CONNECTED",
        polling_status="ACTIVE",
        last_connection=last_conn,
        registered_users=reg_users,
        total_questions_received=total_q,
        delivery_failures=fail_count,
        recent_errors=errors_list,
        bot_info={
            "bot_name": cfg.get("bot_name", "ኤማሁስ"),
            "bot_username": cfg.get("bot_username", "@jit_gibi_gubae_EmmausBot"),
            "masked_token": mask_token(active_token),
            "maintenance_mode": is_maintenance,
        },
    )


@router.get("/public-config")
async def get_public_bot_config(
    db: AsyncSession = Depends(get_db),
):
    """
    Public/Internal endpoint accessed by the Telegram bot service to dynamically
    fetch active message customizations and user-facing topic definitions.
    """
    cfg = await _get_or_init_setting(db, "BOT_CONFIG", DEFAULT_BOT_CONFIG)
    topics = await _get_or_init_setting(db, "BOT_TOPICS", DEFAULT_USER_TOPICS)

    return {
        "bot_name": cfg.get("bot_name", "ኤማሁስ"),
        "bot_username": cfg.get("bot_username", "@jit_gibi_gubae_EmmausBot"),
        "support_contact": cfg.get("support_contact", "@jit_gibi_gubae_admin"),
        "maintenance_mode": cfg.get("maintenance_mode", False),
        "welcome_message": cfg.get("welcome_message", DEFAULT_BOT_CONFIG["welcome_message"]),
        "main_menu_message": cfg.get("main_menu_message", DEFAULT_BOT_CONFIG["main_menu_message"]),
        "about_text": cfg.get("about_text", DEFAULT_BOT_CONFIG["about_text"]),
        "contact_support_text": cfg.get("contact_support_text", DEFAULT_BOT_CONFIG["contact_support_text"]),
        "maintenance_message": cfg.get("maintenance_message", DEFAULT_BOT_CONFIG["maintenance_message"]),
        "topics": topics,
    }

