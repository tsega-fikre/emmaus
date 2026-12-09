import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.models import (
    Role,
    Department,
    Specialization,
    User,
    UserRole,
    SystemSetting,
)

logger = logging.getLogger(__name__)

INITIAL_ROLES = [
    ("SUPER_ADMIN", "የስርዓቱ የበላይ አስተዳዳሪ — ሙሉ ቁጥጥር ያለው"),
    ("SUB_ADMIN", "ረዳት አስተዳዳሪ — ጥያቄዎችን የሚመድብና የሚያጣራ"),
    ("DEPARTMENT_HEAD", "የዘርፍ ኃላፊ — የዘርፉን ጥያቄዎችና ባለሙያዎች የሚመራ"),
    ("DEPUTY_HEAD", "ምክትል የዘርፍ ኃላፊ"),
    ("EXPERT", "የዘርፍ ባለሙያ — ጥያቄዎችን ተቀብሎ መልስ የሚያዘጋጅ"),
    ("QUESTION_SENDER", "ጥያቄ ጠያቂ — በቴሌግራም ጥያቄ የሚያቀርብ"),
]

INITIAL_DEPARTMENTS = [
    {
        "name_am": "ዕቅበተ እምነት",
        "name_en": "ዕቅበተ እምነት",
        "name_om": "ዕቅበተ እምነት",
        "description": "ሃይማኖታዊ ዙሪያ የሚጠየቁ ጥያቄዎች address የሚደረጉበት ነው",
        "description_en": "ሃይማኖታዊ ዙሪያ የሚጠየቁ ጥያቄዎች address የሚደረጉበት ነው",
        "description_om": "ሃይማኖታዊ ዙሪያ የሚጠየቁ ጥያቄዎች address የሚደረጉበት ነው",
        "specializations": [
            ("የመጽሐፍ ቅዱስ ጥናት", "Biblical Studies", "Qo'annaa Macaafa Qulqulluu"),
            ("ሥነ-መለኮት", "Theology", "Tiwooloojii"),
            ("የቤተክርስቲያን ትምህርት", "Church Teachings", "Barumsa Waldaa"),
            ("ሃይማኖታዊ ትምህርት", "Religious Education", "Barnoota Amantii"),
        ],
    },
    {
        "name_am": "Psychology",
        "name_en": "Psychology",
        "name_om": "Psychology",
        "description": "ስነልቦና የአዕምሮ ጭንቀት እና መሰል psychological ችግሮች የመፍትሔ ሀሳብ እና የማማከር አገልግሎት የሚያገኙበት ነው",
        "description_en": "ስነልቦና የአዕምሮ ጭንቀት እና መሰል psychological ችግሮች የመፍትሔ ሀሳብ እና የማማከር አገልግሎት የሚያገኙበት ነው",
        "description_om": "ስነልቦና የአዕምሮ ጭንቀት እና መሰል psychological ችግሮች የመፍትሔ ሀሳብ እና የማማከር አገልግሎት የሚያገኙበት ነው",
        "specializations": [
            ("የአእምሮ ጤና", "Mental Health", "Fayyaa Sammuu"),
            ("የምክር አገልግሎት", "Counseling Services", "Tajaajila Gorsaa"),
            ("የስሜት ድጋፍ", "Emotional Support", "Deeggarsa Miiraa"),
            ("የውጥረት አያያዝ", "Stress Management", "To'annaa Dhiphinaa"),
            ("የባህሪ ጤና", "Behavioral Health", "Fayyaa Amalaa"),
        ],
    },
    {
        "name_am": "የሕይወት",
        "name_en": "የሕይወት",
        "name_om": "የሕይወት",
        "description": "ከመንፈሳዊ የህይወት ጉዳዩች ጋር በተያያዘ የንሰሀ አባት ማገናኘት, የቅዱስ ቅድመ ዝግጅትን በተመለከተ ለጥያቄዎቾ መልስ የሚያገኙበት ነው",
        "description_en": "ከመንፈሳዊ የህይወት ጉዳዩች ጋር በተያያዘ የንሰሀ አባት ማገናኘት, የቅዱስ ቅድመ ዝግጅትን በተመለከተ ለጥያቄዎቾ መልስ የሚያገኙበት ነው",
        "description_om": "ከመንፈሳዊ የህይወት ጉዳዩች ጋር በተያያዘ የንሰሀ አባት ማገናኘት, የቅዱስ ቅድመ ዝግጅትን በተመለከተ ለጥያቄዎቾ መልስ የሚያገኙበት ነው",
        "specializations": [
            ("መንፈሳዊ ምሪት", "Spiritual Guidance", "Qajeelcha Hafuuraa"),
            ("ራስን ማብቃት", "Personal Development", "Guddina Dhuunfaa"),
            ("የሕይወት ክህሎት", "Life Skills", "Dandeettii Jireenyaa"),
        ],
    },
]

INITIAL_SYSTEM_SETTINGS = [
    ("MAX_EXPERT_PENDING_QUESTIONS", "5", "አንድ ባለሙያ በአንድ ጊዜ ሊይዘው የሚችለው ከፍተኛ የጥያቄ ብዛት"),
    ("SENSITIVE_ANSWER_REVIEW_REQUIRED", "true", "ሚስጥራዊ ወይም ስሜታዊ ጥያቄዎች በዘርፍ ኃላፊ መገምገም አለባቸው"),
    ("PUBLIC_CHANNEL_PUBLISHING_ENABLED", "false", "የቴሌግራም ቻናል ህትመት ሁኔታ"),
]


async def init_db_data(session: AsyncSession) -> None:
    # 1. Initialize Roles
    roles_map = {}
    for role_name, desc in INITIAL_ROLES:
        result = await session.execute(select(Role).where(Role.role_name == role_name))
        role = result.scalars().first()
        if not role:
            role = Role(role_name=role_name, description=desc)
            session.add(role)
            await session.flush()
        roles_map[role_name] = role

    # 2. Initialize 5 Departments & Specializations
    #
    # Policy: create missing records; never overwrite fields that an
    # administrator may have edited via the API after initial seeding.
    # The Amharic name (name_am) is the stable lookup key, so it is never
    # changed here.  English and Oromoo translations, and all description
    # fields, are written only on first creation.
    for dept_data in INITIAL_DEPARTMENTS:
        result = await session.execute(select(Department).where(Department.name_am == dept_data["name_am"]))
        dept = result.scalars().first()
        if not dept:
            # First-time creation: seed all fields.
            dept = Department(
                name_am=dept_data["name_am"],
                name_en=dept_data["name_en"],
                name_om=dept_data["name_om"],
                description=dept_data["description"],
                description_en=dept_data["description_en"],
                description_om=dept_data["description_om"],
                is_active=True,
            )
            session.add(dept)
            await session.flush()
        # else: department already exists — leave all fields untouched so that
        # administrator edits made through the API are not silently reverted.

        for spec_tuple in dept_data["specializations"]:
            spec_name_am = spec_tuple[0]
            spec_name_en = spec_tuple[1]
            spec_name_om = spec_tuple[2]
            spec_result = await session.execute(
                select(Specialization).where(
                    Specialization.department_id == dept.id,
                    Specialization.name_am == spec_name_am,
                )
            )
            spec = spec_result.scalars().first()
            if not spec:
                # First-time creation: seed all fields.
                spec = Specialization(
                    department_id=dept.id,
                    name_am=spec_name_am,
                    name_en=spec_name_en,
                    name_om=spec_name_om,
                    description=spec_name_en,
                    is_active=True,
                )
                session.add(spec)
            # else: specialization already exists — leave all fields untouched.

    # 3. Initialize Default Super Admin
    result = await session.execute(select(User).where(User.email == settings.INITIAL_ADMIN_EMAIL))
    admin_user = result.scalars().first()
    if not admin_user:
        admin_user = User(
            email=settings.INITIAL_ADMIN_EMAIL,
            full_name=settings.INITIAL_ADMIN_FULL_NAME,
            hashed_password=get_password_hash(settings.INITIAL_ADMIN_PASSWORD),
            language="am",
            account_status="ACTIVE",
            is_active=True,
        )
        session.add(admin_user)
        await session.flush()

        # Assign SUPER_ADMIN role
        super_admin_role = roles_map["SUPER_ADMIN"]
        user_role = UserRole(
            user_id=admin_user.id,
            role_id=super_admin_role.id,
            assigned_by=admin_user.id,
        )
        session.add(user_role)

    # 4. Initialize System Settings
    for key, val, desc in INITIAL_SYSTEM_SETTINGS:
        result = await session.execute(select(SystemSetting).where(SystemSetting.setting_key == key))
        setting = result.scalars().first()
        if not setting:
            setting = SystemSetting(
                setting_key=key,
                setting_value=val,
                description=desc,
                updated_by=admin_user.id,
            )
            session.add(setting)

    await session.commit()
    logger.info("Database initialized successfully with roles, departments, admin, and settings.")


async def main() -> None:
    from app.db.session import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        await init_db_data(session)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

