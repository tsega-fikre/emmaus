from typing import List, Optional, Dict, Any
from datetime import datetime, timezone, timedelta
import secrets as secrets_module
from fastapi import APIRouter, Depends, HTTPException, status, Query, Header
from sqlalchemy import select, desc, func, text
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import (
    User,
    Role,
    UserRole,
    Department,
    ExpertProfile,
    ExpertSpecialization,
    ExpertAvailability,
    Assignment,
    AuditLog,
    ExpertLinkToken,
)
from app.schemas.schemas import (
    UserResponse,
    UserProfileResponse,
    UserCreate,
    UserUpdate,
    ExpertProfileResponse,
    ExpertProfileCreate,
    ExpertProfileUpdate,
    ExpertProfileDetailResponse,
    ExpertAvailabilityScheduleCreate,
    ExpertAvailabilityScheduleResponse,
    ExpertVerificationRequest,
    ExpertSpecializationAssignRequest,
    ExpertWorkloadResponse,
)
from app.core.security import get_password_hash
from app.core.permissions import (
    require_roles,
    get_current_active_user,
    get_current_user,
    is_super_admin,
    is_sub_admin,
    is_department_head,
    get_department_head_dept_ids,
    is_department_head_or_deputy,
    get_user_department_ids,
    can_view_expert_departments,
    assert_can_view_expert,
)
from app.services.expert_service import expert_service


async def _lock_account_state_changes(db: AsyncSession) -> None:
    """Serialize account-state transitions across application workers.

    On PostgreSQL this acquires a transaction-scoped advisory lock keyed to
    the EMMAUS namespace (0x454D4D41) and resource 1. The lock is released
    automatically when the transaction commits or rolls back, so no explicit
    release is required.

    On SQLite (used in the test suite) no locking is needed because SQLite
    serialises writes itself.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        # Transaction-scoped, application-specific lock; no schema object or
        # persistent lock row is required. Hold it through the caller's commit.
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:namespace, :resource)"),
            {"namespace": 0x454D4D41, "resource": 1},
        )
    elif dialect != "sqlite":
        raise RuntimeError("Account state changes require PostgreSQL transaction locking")


async def _lock_active_super_admins(db: AsyncSession) -> list[str]:
    """Return and lock the current active Super Admin rows in stable order.

    On PostgreSQL, WITH FOR UPDATE prevents concurrent transactions from
    modifying these rows between the count check and the final commit.
    On SQLite the FOR UPDATE hint is silently ignored (SQLite has no row
    locks), which is acceptable in the isolated test environment.
    """
    stmt = (
        select(User.id)
        .where(
            User.is_active.is_(True),
            User.account_status == "ACTIVE",
        )
        .where(User.roles.any(UserRole.role.has(Role.role_name == "SUPER_ADMIN")))
        .order_by(User.id)
        .with_for_update(of=User)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())




def _get_role_dept_ids(user: Optional[User]) -> list[str]:
    if not user or not user.roles:
        return []
    return [ur.department_id for ur in user.roles if ur.department_id]


async def _assert_expert_visible_by_id(
    db: AsyncSession,
    current_user: User,
    expert_id: str,
) -> ExpertProfile:
    stmt = (
        select(ExpertProfile)
        .where(ExpertProfile.id == expert_id)
        .options(selectinload(ExpertProfile.user).selectinload(User.roles))
    )
    res = await db.execute(stmt)
    expert = res.scalars().first()
    if not expert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ባለሙያው አልተገኘም (Expert not found)",
        )
    assert_can_view_expert(current_user, _get_role_dept_ids(expert.user), expert.user_id)
    return expert


router = APIRouter()


@router.get("/me", response_model=UserProfileResponse)
async def get_my_user_profile(
    current_user: User = Depends(get_current_active_user),
):
    """Returns current authenticated user details, roles, and department affiliations."""
    has_sender_role = any(ur.role.role_name == "QUESTION_SENDER" for ur in current_user.roles if ur.role)
    if has_sender_role:
        return UserProfileResponse(
            id=current_user.id,
            email=None,
            full_name="ቴሌግራም ተጠቃሚ",
            phone_number=None,
            language=current_user.language or "am",
            account_status=current_user.account_status,
            is_active=current_user.is_active,
            roles=[
                {
                    "id": ur.id,
                    "role_id": ur.role_id,
                    "role_name": "QUESTION_SENDER",
                    "department_id": None,
                    "department_name": None,
                }
                for ur in current_user.roles
                if ur.role and ur.role.role_name == "QUESTION_SENDER"
            ],
            expert_profile_id=None,
        )

    user_roles = []
    for ur in current_user.roles:
        if ur.role:
            user_roles.append({
                "id": ur.id,
                "role_id": ur.role_id,
                "role_name": ur.role.role_name,
                "department_id": ur.department_id,
                "department_name": ur.department.name_am if ur.department else None,
            })

    return UserProfileResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
        language=current_user.language,
        account_status=current_user.account_status,
        is_active=current_user.is_active,
        roles=user_roles,
        expert_profile_id=current_user.expert_profile.id if current_user.expert_profile else None,
    )


@router.put("/me", response_model=UserProfileResponse)
async def update_my_user_profile(
    u_in: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Allows current authenticated user to update their profile settings such as language preference."""
    has_sender_role = any(ur.role.role_name == "QUESTION_SENDER" for ur in current_user.roles if ur.role)

    if u_in.language is not None:
        if u_in.language not in ("am", "en", "om"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported language '{u_in.language}'. Must be 'am', 'en', or 'om'.",
            )
        current_user.language = u_in.language

    # QUESTION_SENDER cannot set full_name or phone_number
    if not has_sender_role:
        if u_in.full_name is not None:
            current_user.full_name = u_in.full_name
        if u_in.phone_number is not None:
            current_user.phone_number = u_in.phone_number

    if u_in.password:
        current_user.hashed_password = get_password_hash(u_in.password)

    await db.commit()
    await db.refresh(current_user)

    if has_sender_role:
        return UserProfileResponse(
            id=current_user.id,
            email=None,
            full_name="ቴሌግራም ተጠቃሚ",
            phone_number=None,
            language=current_user.language or "am",
            account_status=current_user.account_status,
            is_active=current_user.is_active,
            roles=[
                {
                    "id": ur.id,
                    "role_id": ur.role_id,
                    "role_name": "QUESTION_SENDER",
                    "department_id": None,
                    "department_name": None,
                }
                for ur in current_user.roles
                if ur.role and ur.role.role_name == "QUESTION_SENDER"
            ],
            expert_profile_id=None,
        )

    user_roles = []
    for ur in current_user.roles:
        if ur.role:
            user_roles.append({
                "id": ur.id,
                "role_id": ur.role_id,
                "role_name": ur.role.role_name,
                "department_id": ur.department_id,
                "department_name": ur.department.name_am if ur.department else None,
            })

    return UserProfileResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
        language=current_user.language,
        account_status=current_user.account_status,
        is_active=current_user.is_active,
        roles=user_roles,
        expert_profile_id=current_user.expert_profile.id if current_user.expert_profile else None,
    )


@router.get("", response_model=List[UserResponse])
async def list_users(
    role_name: Optional[str] = Query(None),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    # QUESTION_SENDER accounts are never returned through administrative user-management
    if role_name == "QUESTION_SENDER":
        return []

    stmt = (
        select(User)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
        .where(~User.roles.any(UserRole.role.has(Role.role_name == "QUESTION_SENDER")))
        .where(User.account_status != "DELETED")
        .order_by(desc(User.created_at))
    )

    if role_name:
        stmt = stmt.join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id).where(Role.role_name == role_name)

    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    users = result.scalars().all()

    caller_is_super = is_super_admin(current_user)
    resp = []
    for u in users:
        if not caller_is_super:
            if not can_view_expert_departments(current_user, _get_role_dept_ids(u), u.id):
                continue
        roles_data = []
        for ur in u.roles:
            if ur.role:
                roles_data.append({
                    "id": ur.id,
                    "role_id": ur.role_id,
                    "role_name": ur.role.role_name,
                    "department_id": ur.department_id,
                    "department_name": ur.department.name_am if ur.department else None,
                })
        resp.append(
            UserResponse(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                phone_number=u.phone_number,
                language=u.language,
                account_status=u.account_status,
                is_active=u.is_active,
                created_at=u.created_at,
                updated_at=u.updated_at,
                roles=roles_data,
            )
        )
    return resp


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    u_in: UserCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    # Role Hierarchy Enforcement:
    # SUB_ADMIN cannot create SUPER_ADMIN or SUB_ADMIN accounts
    caller_is_super = is_super_admin(current_user)
    if not caller_is_super:
        for r in u_in.role_names:
            if r in ["SUPER_ADMIN", "SUB_ADMIN"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="ንዑስ አስተዳዳሪ የበላይ ወይም ንዑስ አስተዳዳሪዎችን መፍጠር አይችልም",
                )

    if u_in.email:
        existing = await db.execute(select(User).where(User.email == u_in.email))
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="ይህ ኢሜይል ቀድሞ ተመዝግቧል")

    hashed_pw = get_password_hash(u_in.password) if u_in.password else None
    user = User(
        email=u_in.email,
        full_name=u_in.full_name,
        phone_number=u_in.phone_number,
        telegram_user_id=u_in.telegram_user_id,
        hashed_password=hashed_pw,
        language=u_in.language or "am",
        account_status=u_in.account_status or "ACTIVE",
        is_active=u_in.is_active if u_in.is_active is not None else True,
    )
    db.add(user)
    await db.flush()

    # Assign Roles
    roles_data = []
    for r_name in u_in.role_names:
        r_stmt = select(Role).where(Role.role_name == r_name)
        r_res = await db.execute(r_stmt)
        role = r_res.scalars().first()
        if role:
            # Handle department association if provided
            dept_id = u_in.department_ids[0] if u_in.department_ids else None
            ur = UserRole(
                user_id=user.id,
                role_id=role.id,
                department_id=dept_id,
                assigned_by=current_user.id,
            )
            db.add(ur)
            await db.flush()

            # Fetch department name for response
            dept_name = None
            if dept_id:
                d_stmt = select(Department).where(Department.id == dept_id)
                d_res = await db.execute(d_stmt)
                dept = d_res.scalars().first()
                if dept:
                    dept_name = dept.name_am

            roles_data.append({
                "id": ur.id,
                "role_id": role.id,
                "role_name": role.role_name,
                "department_id": dept_id,
                "department_name": dept_name,
            })

    # If EXPERT role, auto-create ExpertProfile
    if "EXPERT" in u_in.role_names:
        profile = ExpertProfile(
            user_id=user.id,
            professional_title="ባለሙያ",
            verification_status="VERIFIED",
            availability_status="AVAILABLE",
            verified_by=current_user.id,
            verified_at=datetime.now(timezone.utc),
        )
        db.add(profile)

    audit = AuditLog(
        actor_id=current_user.id,
        action="USER_CREATED",
        entity_type="User",
        entity_id=user.id,
        new_values={
            "email": user.email,
            "roles": u_in.role_names,
            "created_by": current_user.full_name,
        },
    )
    db.add(audit)

    await db.commit()
    await db.refresh(user)

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        language=user.language,
        account_status=user.account_status,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=roles_data,
    )


@router.get("/experts", response_model=List[ExpertProfileResponse])
async def list_experts(
    department_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    caller_is_super = is_super_admin(current_user)
    if department_id and not caller_is_super:
        if not is_department_head(current_user) or department_id not in get_department_head_dept_ids(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="የሌላ ዘርፍ ባለሙያዎችን የማየት ፈቃድ የለዎትም",
            )

    stmt = (
        select(ExpertProfile)
        .join(User, ExpertProfile.user_id == User.id)
        .where(User.account_status != "DELETED")
        .options(
            selectinload(ExpertProfile.user).selectinload(User.roles).selectinload(UserRole.department),
            selectinload(ExpertProfile.specializations).selectinload(ExpertSpecialization.specialization),
        )
        .order_by(desc(ExpertProfile.created_at))
    )
    result = await db.execute(stmt)
    profiles = result.scalars().all()

    # Query active assignment counts in a single batch
    ac_stmt = (
        select(Assignment.expert_id, func.count(Assignment.id))
        .where(Assignment.assignment_status.in_(["PENDING", "ACCEPTED"]))
        .group_by(Assignment.expert_id)
    )
    ac_res = await db.execute(ac_stmt)
    active_counts = dict(ac_res.all())

    # Map user departments
    dept_stmt = (
        select(UserRole.user_id, Department.name_am)
        .join(Department, UserRole.department_id == Department.id)
    )
    dept_res = await db.execute(dept_stmt)
    user_depts = dict(dept_res.all())

    resp = []
    for p in profiles:
        exp_dept_ids = _get_role_dept_ids(p.user)
        if not can_view_expert_departments(current_user, exp_dept_ids, p.user_id):
            continue
        if department_id and department_id not in exp_dept_ids:
            continue

        specs = []
        for s in p.specializations:
            specs.append({
                "id": s.id,
                "specialization_id": s.specialization_id,
                "specialization_name": s.specialization.name_am if s.specialization else "",
                "verification_status": s.verification_status,
            })
        resp.append(
            ExpertProfileResponse(
                id=p.id,
                user_id=p.user_id,
                user_full_name=p.user.full_name if p.user else "ባለሙያ",
                department_name=user_depts.get(p.user_id, "አጠቃላይ"),
                professional_title=p.professional_title,
                qualifications=p.qualifications,
                experience=p.experience,
                maximum_pending_questions=p.maximum_pending_questions,
                availability_status=p.availability_status,
                verification_status=p.verification_status,
                verified_at=p.verified_at,
                specializations=specs,
                active_assignments_count=active_counts.get(p.id, 0),
            )
        )
    return resp


@router.get("/experts/workload-summary", response_model=List[ExpertWorkloadResponse])
async def list_experts_workload_summary(
    department_id: Optional[str] = Query(None),
    current_user: User = Depends(require_roles(["SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD"])),
    db: AsyncSession = Depends(get_db),
):
    """Returns workload, utilization, and capacity status for visible experts."""
    caller_is_super = is_super_admin(current_user)
    if department_id and not caller_is_super:
        if not is_department_head(current_user) or department_id not in get_department_head_dept_ids(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="የሌላ ዘርፍ ባለሙያዎችን የማየት ፈቃድ የለዎትም",
            )

    stmt = (
        select(ExpertProfile)
        .join(User, ExpertProfile.user_id == User.id)
        .where(User.account_status != "DELETED")
        .options(
            selectinload(ExpertProfile.user).selectinload(User.roles),
            selectinload(ExpertProfile.specializations),
        )
    )
    res = await db.execute(stmt)
    experts = res.scalars().all()

    summaries = []
    for exp in experts:
        exp_dept_ids = _get_role_dept_ids(exp.user)
        if not can_view_expert_departments(current_user, exp_dept_ids, exp.user_id):
            continue
        metrics = await expert_service.get_expert_workload_metrics(db, exp)
        if department_id and department_id not in exp_dept_ids:
            continue
        summaries.append(ExpertWorkloadResponse(**metrics))
    return summaries


@router.get("/experts/{expert_id}", response_model=ExpertProfileDetailResponse)
async def get_expert_detail(
    expert_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    expert = await expert_service.get_expert_or_404(db, expert_id)
    metrics = await expert_service.get_expert_workload_metrics(db, expert)

    specs = [
        {
            "id": s.id,
            "specialization_id": s.specialization_id,
            "specialization_name": s.specialization.name_am if s.specialization else "",
            "verification_status": s.verification_status,
        }
        for s in expert.specializations
    ]

    schedules = [
        ExpertAvailabilityScheduleResponse(
            id=sch.id,
            expert_id=sch.expert_id,
            day_of_week=sch.day_of_week,
            start_time=sch.start_time,
            end_time=sch.end_time,
            is_active=sch.is_active,
            notes=sch.notes,
            updated_at=sch.updated_at,
        )
        for sch in expert.availability_schedules
    ]

    return ExpertProfileDetailResponse(
        id=expert.id,
        user_id=expert.user_id,
        user_full_name=expert.user.full_name if expert.user else "ባለሙያ",
        email=expert.user.email if expert.user else None,
        phone_number=expert.user.phone_number if expert.user else None,
        department_id=metrics["department_id"],
        department_name=metrics["department_name"],
        professional_title=expert.professional_title,
        qualifications=expert.qualifications,
        experience=expert.experience,
        maximum_pending_questions=expert.maximum_pending_questions,
        availability_status=expert.availability_status,
        verification_status=expert.verification_status,
        verified_at=expert.verified_at,
        specializations=specs,
        active_assignments_count=metrics["active_questions_count"],
        schedules=schedules,
        workload=ExpertWorkloadResponse(**metrics),
    )


@router.put("/experts/{expert_id}", response_model=ExpertProfileResponse)
async def update_expert_profile(
    expert_id: str,
    update_in: ExpertProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    expert = await expert_service.update_expert_profile(db, expert_id, update_in, current_user)
    specs = [
        {
            "id": s.id,
            "specialization_id": s.specialization_id,
            "specialization_name": s.specialization.name_am if s.specialization else "",
            "verification_status": s.verification_status,
        }
        for s in expert.specializations
    ]
    return ExpertProfileResponse(
        id=expert.id,
        user_id=expert.user_id,
        user_full_name=expert.user.full_name if expert.user else "ባለሙያ",
        professional_title=expert.professional_title,
        qualifications=expert.qualifications,
        experience=expert.experience,
        maximum_pending_questions=expert.maximum_pending_questions,
        availability_status=expert.availability_status,
        verification_status=expert.verification_status,
        verified_at=expert.verified_at,
        specializations=specs,
    )


@router.post("/experts/{expert_id}/verify", response_model=ExpertProfileResponse)
async def verify_expert(
    expert_id: str,
    verify_in: ExpertVerificationRequest,
    current_user: User = Depends(require_roles(["SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD"])),
    db: AsyncSession = Depends(get_db),
):
    """Verify or reject expert profile by Super Admin or Department Head."""
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    expert = await expert_service.verify_expert(
        db, expert_id, verify_in.verification_status, current_user, verify_in.notes
    )
    specs = [
        {
            "id": s.id,
            "specialization_id": s.specialization_id,
            "specialization_name": s.specialization.name_am if s.specialization else "",
            "verification_status": s.verification_status,
        }
        for s in expert.specializations
    ]
    return ExpertProfileResponse(
        id=expert.id,
        user_id=expert.user_id,
        user_full_name=expert.user.full_name if expert.user else "ባለሙያ",
        professional_title=expert.professional_title,
        qualifications=expert.qualifications,
        experience=expert.experience,
        maximum_pending_questions=expert.maximum_pending_questions,
        availability_status=expert.availability_status,
        verification_status=expert.verification_status,
        verified_at=expert.verified_at,
        specializations=specs,
    )


@router.put("/experts/{expert_id}/availability", response_model=ExpertProfileResponse)
async def update_expert_availability(
    expert_id: str,
    status_str: str = Query(..., description="AVAILABLE, BUSY, AWAY, ON_LEAVE, UNAVAILABLE"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Quick toggle availability status."""
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    expert = await expert_service.toggle_availability(db, expert_id, status_str, current_user)
    specs = [
        {
            "id": s.id,
            "specialization_id": s.specialization_id,
            "specialization_name": s.specialization.name_am if s.specialization else "",
            "verification_status": s.verification_status,
        }
        for s in expert.specializations
    ]
    return ExpertProfileResponse(
        id=expert.id,
        user_id=expert.user_id,
        user_full_name=expert.user.full_name if expert.user else "ባለሙያ",
        professional_title=expert.professional_title,
        qualifications=expert.qualifications,
        experience=expert.experience,
        maximum_pending_questions=expert.maximum_pending_questions,
        availability_status=expert.availability_status,
        verification_status=expert.verification_status,
        verified_at=expert.verified_at,
        specializations=specs,
    )


@router.get("/experts/{expert_id}/workload", response_model=ExpertWorkloadResponse)
async def get_expert_workload(
    expert_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    expert = await expert_service.get_expert_or_404(db, expert_id)
    metrics = await expert_service.get_expert_workload_metrics(db, expert)
    return ExpertWorkloadResponse(**metrics)


@router.post("/experts/{expert_id}/schedules", response_model=ExpertAvailabilityScheduleResponse)
async def add_expert_schedule(
    expert_id: str,
    schedule_in: ExpertAvailabilityScheduleCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    schedule = await expert_service.add_schedule(db, expert_id, schedule_in)
    return ExpertAvailabilityScheduleResponse(
        id=schedule.id,
        expert_id=schedule.expert_id,
        day_of_week=schedule.day_of_week,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        is_active=schedule.is_active,
        notes=schedule.notes,
        updated_at=schedule.updated_at,
    )


@router.delete("/experts/{expert_id}/schedules/{schedule_id}")
async def delete_expert_schedule(
    expert_id: str,
    schedule_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _assert_expert_visible_by_id(db, current_user, expert_id)
    await expert_service.delete_schedule(db, expert_id, schedule_id)
    return {"status": "success", "message": "የጊዜ ሠሌዳው ተሰርዟል (Schedule removed successfully)"}


@router.post("/experts/{expert_id}/specializations")
async def assign_expert_specializations(
    expert_id: str,
    assign_in: ExpertSpecializationAssignRequest,
    current_user: User = Depends(require_roles(["SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD"])),
    db: AsyncSession = Depends(get_db),
):
    # Narrow exception: SUB_ADMIN may manage specializations without gaining
    # general cross-department expert list/detail/workload/answer visibility.
    if not is_sub_admin(current_user):
        await _assert_expert_visible_by_id(db, current_user, expert_id)
    specs = await expert_service.assign_specializations(
        db, expert_id, assign_in.specialization_ids, current_user
    )
    return {"status": "success", "specializations": specs}


@router.delete("/experts/{expert_id}/specializations/{spec_id}")
async def delete_expert_specialization(
    expert_id: str,
    spec_id: str,
    current_user: User = Depends(require_roles(["SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD"])),
    db: AsyncSession = Depends(get_db),
):
    # Narrow exception: SUB_ADMIN may remove specializations without gaining
    # general cross-department expert list/detail/workload/answer visibility.
    if not is_sub_admin(current_user):
        await _assert_expert_visible_by_id(db, current_user, expert_id)
    await expert_service.delete_specialization(db, expert_id, spec_id)
    return {"status": "success", "message": "የሙያ ዘርፉ ተሰርዟል (Specialization removed)"}


# ==============================================================================
# Parameterized User Routes (must be placed at the bottom)
# ==============================================================================
@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(
    user_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
    )
    result = await db.execute(stmt)
    u = result.scalars().first()
    if not u:
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    # Accounts with QUESTION_SENDER role are not accessible via dashboard user-management
    if any(ur.role.role_name == "QUESTION_SENDER" for ur in u.roles if ur.role):
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    # Enforce strict department-level visibility for all non-SUPER_ADMIN callers
    if not is_super_admin(current_user):
        assert_can_view_expert(current_user, _get_role_dept_ids(u), u.id)

    roles_data = []
    for ur in u.roles:
        if ur.role:
            roles_data.append({
                "id": ur.id,
                "role_id": ur.role_id,
                "role_name": ur.role.role_name,
                "department_id": ur.department_id,
                "department_name": ur.department.name_am if ur.department else None,
            })

    return UserResponse(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        phone_number=u.phone_number,
        language=u.language,
        account_status=u.account_status,
        is_active=u.is_active,
        created_at=u.created_at,
        updated_at=u.updated_at,
        roles=roles_data,
    )


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    u_in: UserUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    # Determine upfront whether the requested change could remove SUPER_ADMIN
    # privileges from the target, so we can decide on locking before loading.
    # We perform a lightweight pre-check here; the authoritative check comes
    # after the row is locked and re-read.
    role_change_may_remove_super = (
        u_in.role_names is not None
        # We don't yet know target_is_super, so we take the lock whenever
        # role_names is supplied and SUPER_ADMIN is absent from the new list.
        # The actual guard runs after the row is loaded.
        and "SUPER_ADMIN" not in u_in.role_names
    )

    # Acquire the advisory lock and row-lock whenever:
    #   • account status or is_active changes, OR
    #   • role_names is supplied without SUPER_ADMIN (could strip the last SA)
    needs_lock = (
        u_in.is_active is not None
        or u_in.account_status is not None
        or role_change_may_remove_super
    )
    if needs_lock:
        await _lock_account_state_changes(db)

    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
    )
    if needs_lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    result = await db.execute(stmt)
    target_user = result.scalars().first()
    if not target_user:
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    # Accounts with QUESTION_SENDER role are not manageable via dashboard
    if any(ur.role.role_name == "QUESTION_SENDER" for ur in target_user.roles if ur.role):
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    caller_is_super = is_super_admin(current_user)
    target_is_super = is_super_admin(target_user)
    target_is_sub = any(ur.role.role_name == "SUB_ADMIN" for ur in target_user.roles if ur.role)

    # Security rule: SUB_ADMIN CANNOT modify, disable, or delete a SUPER_ADMIN or SUB_ADMIN account
    if (target_is_super or target_is_sub) and not caller_is_super:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="የዋና አስተዳዳሪን ወይም ሌላ ንዑስ አስተዳዳሪዎችን ማሻሻል ወይም ማገድ አይፈቀድም (ንዑስ አስተዳዳሪ የበላይ ወይም ሌላ ንዑስ አስተዳዳሪዎችን ማሻሻል አይችልም)",
        )

    # Security rule: SUB_ADMIN cannot promote any user to SUPER_ADMIN or SUB_ADMIN
    if u_in.role_names and not caller_is_super:
        for r in u_in.role_names:
            if r in ["SUPER_ADMIN", "SUB_ADMIN"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="ንዑስ አስተዳዳሪ የበላይ ወይም ንዑስ አስተዳዳሪ ሚና መስጠት አይችልም",
                )

    # -----------------------------------------------------------------------
    # Last-active-Super-Admin protection.
    #
    # This guard fires when ANY of the following would leave zero active SAs:
    #   1. Explicit deactivation/suspension of an active SA.
    #   2. role_names update that strips SUPER_ADMIN from an active SA.
    #
    # In both cases the advisory lock has already been acquired above, and
    # _lock_active_super_admins() issues a SELECT … FOR UPDATE on the SA rows
    # so concurrent transactions block until ours commits.
    # -----------------------------------------------------------------------
    target_is_active_super = (
        target_is_super
        and target_user.is_active
        and target_user.account_status == "ACTIVE"
    )

    # Case 1: status/active-flag change deactivates the user.
    deactivation_requested = u_in.is_active is False or u_in.account_status in [
        "SUSPENDED",
        "DEACTIVATED",
    ]
    if target_is_active_super and deactivation_requested:
        active_super_admin_ids = await _lock_active_super_admins(db)
        if len(active_super_admin_ids) <= 1:
            raise HTTPException(
                status_code=400,
                detail="ብቸኛውን የበላይ አስተዳዳሪ ማገድ ወይም ማቦዘን አይቻልም",
            )

    # Case 2: role update strips SUPER_ADMIN from an active SA.
    if target_is_active_super and u_in.role_names is not None and "SUPER_ADMIN" not in u_in.role_names:
        active_super_admin_ids = await _lock_active_super_admins(db)
        if len(active_super_admin_ids) <= 1:
            raise HTTPException(
                status_code=400,
                detail="ብቸኛውን የበላይ አስተዳዳሪ ሚና ማስወገድ አይቻልም",
            )

    was_active = target_user.is_active and target_user.account_status == "ACTIVE"
    previous_status = {
        "is_active": target_user.is_active,
        "account_status": target_user.account_status,
    }

    # Apply profile / status updates
    if u_in.full_name is not None:
        target_user.full_name = u_in.full_name
    if u_in.phone_number is not None:
        target_user.phone_number = u_in.phone_number
    if u_in.language is not None:
        target_user.language = u_in.language
    if u_in.account_status is not None:
        target_user.account_status = u_in.account_status
    if u_in.is_active is not None:
        target_user.is_active = u_in.is_active
    if u_in.password:
        target_user.hashed_password = get_password_hash(u_in.password)

    is_now_active = target_user.is_active and target_user.account_status == "ACTIVE"
    transition_action = None
    if was_active and not is_now_active:
        target_user.auth_version += 1
        transition_action = "USER_DEACTIVATED"
    elif not was_active and is_now_active:
        # Rotate again on reactivation so no token from any earlier account
        # state can become valid if status was changed through another path.
        target_user.auth_version += 1
        transition_action = "USER_REACTIVATED"

    # -----------------------------------------------------------------------
    # Role update — differential assignment (Fix C).
    #
    # Instead of deleting every existing UserRole and recreating them all, we
    # diff the requested set against what already exists:
    #   • Rows whose (role_name, department_id) pair appears in BOTH the old
    #     and the new set are left completely untouched — their id, assigned_by,
    #     and assigned_at are preserved.
    #   • Rows that are in the old set but not in the new set are deleted.
    #   • Rows that are in the new set but not in the old set are inserted with
    #     the current admin as assigned_by.
    #
    # The department_id used for newly added roles is taken from the first
    # element of u_in.department_ids (same behaviour as the previous code).
    # -----------------------------------------------------------------------
    roles_changed = False
    removed_role_names: list[str] = []
    added_role_names: list[str] = []

    if u_in.role_names is not None:
        dept_id = u_in.department_ids[0] if u_in.department_ids else None

        # Build a dict of currently-assigned roles: role_name -> UserRole row.
        existing_by_name: dict[str, UserRole] = {
            ur.role.role_name: ur
            for ur in target_user.roles
            if ur.role
        }
        requested_names = set(u_in.role_names)
        existing_names = set(existing_by_name.keys())

        # Roles to remove
        for name in existing_names - requested_names:
            await db.delete(existing_by_name[name])
            removed_role_names.append(name)
            roles_changed = True

        # Update department_id for retained roles when department_ids is explicitly provided
        if u_in.department_ids is not None:
            for name in existing_names & requested_names:
                existing_ur = existing_by_name[name]
                if existing_ur.department_id != dept_id:
                    existing_ur.department_id = dept_id
                    roles_changed = True

        # Roles to add
        for r_name in requested_names - existing_names:
            r_stmt = select(Role).where(Role.role_name == r_name)
            r_res = await db.execute(r_stmt)
            role = r_res.scalars().first()
            if role:
                new_ur = UserRole(
                    user_id=target_user.id,
                    role_id=role.id,
                    department_id=dept_id,
                    assigned_by=current_user.id,
                )
                db.add(new_ur)
                added_role_names.append(r_name)
                roles_changed = True

        if roles_changed:
            await db.flush()

    profile_changed = any(
        value is not None
        for value in (u_in.full_name, u_in.phone_number, u_in.language, u_in.password)
    )
    status_changed = (
        previous_status["is_active"] != target_user.is_active
        or previous_status["account_status"] != target_user.account_status
    )
    if transition_action or profile_changed or status_changed or roles_changed:
        audit_new_values: dict = {
            "full_name": target_user.full_name,
            "account_status": target_user.account_status,
            "is_active": target_user.is_active,
            "language": target_user.language,
        }
        if roles_changed:
            audit_new_values["roles_removed"] = removed_role_names
            audit_new_values["roles_added"] = added_role_names
        audit = AuditLog(
            actor_id=current_user.id,
            action=transition_action or "USER_UPDATED",
            entity_type="User",
            entity_id=target_user.id,
            previous_values=previous_status,
            new_values=audit_new_values,
        )
        db.add(audit)

    await db.commit()

    # Re-fetch target_user with selectinload so the roles/department
    # relationships are properly loaded for the response (newly-added UserRole
    # rows are not covered by the pre-commit selectinload).
    stmt_refresh = (
        select(User)
        .where(User.id == target_user.id)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
        .execution_options(populate_existing=True)
    )
    result_refresh = await db.execute(stmt_refresh)
    target_user = result_refresh.scalars().first()

    roles_data = []
    for ur in target_user.roles:
        if ur.role:
            roles_data.append({
                "id": ur.id,
                "role_id": ur.role_id,
                "role_name": ur.role.role_name,
                "department_id": ur.department_id,
                "department_name": ur.department.name_am if ur.department else None,
            })

    return UserResponse(
        id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        phone_number=target_user.phone_number,
        language=target_user.language,
        account_status=target_user.account_status,
        is_active=target_user.is_active,
        created_at=target_user.created_at,
        updated_at=target_user.updated_at,
        roles=roles_data,
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    if current_user.id == user_id:
        raise HTTPException(status_code=400, detail="የራስዎን መለያ መሰረዝ አይችሉም")

    await _lock_account_state_changes(db)
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    target_user = res.scalars().first()
    if not target_user:
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    # Accounts with QUESTION_SENDER role are not deletable via dashboard
    if any(ur.role.role_name == "QUESTION_SENDER" for ur in target_user.roles if ur.role):
        raise HTTPException(status_code=404, detail="ተጠቃሚው አልተገኘም")

    target_is_super = is_super_admin(target_user)
    if target_is_super and target_user.is_active and target_user.account_status == "ACTIVE":
        active_super_admin_ids = await _lock_active_super_admins(db)
        active_super_count = len(active_super_admin_ids)
        if active_super_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="ብቸኛውን የበላይ አስተዳዳሪ መሰረዝ አይቻልም",
            )

    # DELETE remains API-compatible but now suspends access without removing
    # the user or any related business/history records.
    if target_user.is_active or target_user.account_status == "ACTIVE":
        previous_status = {
            "is_active": target_user.is_active,
            "account_status": target_user.account_status,
        }
        target_user.is_active = False
        target_user.account_status = "DEACTIVATED"
        target_user.auth_version += 1
        db.add(AuditLog(
            actor_id=current_user.id,
            action="USER_DEACTIVATED",
            entity_type="User",
            entity_id=user_id,
            previous_values=previous_status,
            new_values={"is_active": False, "account_status": "DEACTIVATED"},
        ))
    await db.commit()
    return None


# ==============================================================================
# Expert Telegram Account Linking
# ==============================================================================

_LINK_TOKEN_TTL_HOURS = 24


@router.post("/experts/{expert_id}/generate-link-token")
async def generate_expert_link_token(
    expert_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Admin-only: Generate a single-use 24-hour token that an expert can send
    to the bot via /link_account to securely bind their Telegram account.

    The token is returned only in this response. Store it safely and
    deliver it to the expert through a trusted channel (e.g. email, in person).
    It is NEVER logged in audit_logs in plain text; only a masked prefix is stored.

    Security:
    - Only SUPER_ADMIN may call this endpoint.
    - Each call invalidates any unexpired tokens for the same expert (one active
      token at a time — prevents token accumulation).
    - The expert's existing telegram_user_id must be NULL; already-linked accounts
      cannot receive a new token (admin must unlink first).
    - Token is 48 URL-safe characters from secrets.token_urlsafe (288 bits entropy).
    """
    # Resolve expert profile → user
    exp_stmt = select(ExpertProfile).where(ExpertProfile.id == expert_id).options(
        selectinload(ExpertProfile.user)
    )
    exp_res = await db.execute(exp_stmt)
    expert = exp_res.scalars().first()
    if not expert:
        raise HTTPException(status_code=404, detail="ባለሙያው አልተገኘም")

    target_user = expert.user
    if not target_user:
        raise HTTPException(status_code=404, detail="ባለሙያው ጋር ተጠቃሚ መለያ አልተሳሰረም")

    if target_user.telegram_user_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "ይህ ባለሙያ ቀደም ሲሎ ቴሌግራም ተሳስሯል። "
                "አስቀድሞ ያለውን ቴሌግራም ማሰር ሲፈታ ሌላ ቶከን ማስወጣት ይቻላል።"
            ),
        )

    if not target_user.is_active or target_user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ንቁ ያልሆነ ወይም የታገደ ተጠቃሚ መለያ ቴሌግራም ሊሳሰር አይችልም",
        )

    now = datetime.now(timezone.utc)

    # Revoke any unexpired tokens for this user (one active token at a time)
    old_tokens_stmt = select(ExpertLinkToken).where(
        ExpertLinkToken.user_id == target_user.id,
        ExpertLinkToken.consumed_at.is_(None),
    )
    old_res = await db.execute(old_tokens_stmt)
    for old_tok in old_res.scalars().all():
        # Revoke only if actually unexpired — handle both aware and naive datetimes
        exp = old_tok.expires_at
        if exp is not None:
            if exp.tzinfo is None:
                from datetime import timezone as _tz
                exp = exp.replace(tzinfo=_tz.utc)
            if exp > now:
                old_tok.consumed_at = now
                old_tok.consumed_by_telegram_id = "REVOKED_BY_ADMIN"

    # Generate a new token
    raw_token = secrets_module.token_urlsafe(36)  # 48 chars, 288 bits entropy
    link_token = ExpertLinkToken(
        user_id=target_user.id,
        token=raw_token,
        created_by=current_user.id,
        expires_at=now + timedelta(hours=_LINK_TOKEN_TTL_HOURS),
    )
    db.add(link_token)

    # Audit — store only the first 8 characters as a masked reference
    db.add(AuditLog(
        actor_id=current_user.id,
        action="EXPERT_LINK_TOKEN_GENERATED",
        entity_type="ExpertLinkToken",
        entity_id=link_token.id,
        new_values={
            "expert_id": expert_id,
            "user_id": target_user.id,
            "token_prefix": raw_token[:8] + "…",
            "expires_at": link_token.expires_at.isoformat(),
        },
    ))
    await db.commit()

    return {
        "link_token": raw_token,
        "expires_at": link_token.expires_at.isoformat(),
        "instruction": (
            f"ባለሙያው ቴሌግራም ቦቱን ከፍቶ ይህን ትዕዛዝ ይላኩ: "
            f"/link_account {raw_token}"
        ),
        "instruction_en": (
            f"The expert must open the Telegram bot and send: "
            f"/link_account {raw_token}"
        ),
        "ttl_hours": _LINK_TOKEN_TTL_HOURS,
    }


@router.post("/experts/consume-link-token")
async def consume_expert_link_token(
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret"),
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    token: str = Query(..., description="The link token sent by the expert"),
    db: AsyncSession = Depends(get_db),
):
    """
    Bot-only: Consume a link token and bind the calling expert's Telegram ID
    to their user account.

    Called by the bot when an expert sends /link_account <token>.
    Authentication: X-Bot-Service-Secret + X-Telegram-User-Id headers.

    Security:
    - Bot service secret verified with constant-time compare.
    - Token must be unexpired, unconsumed, and exactly match a stored token.
    - The telegram_user_id being linked must not already belong to another account.
    - After successful linking, the token is permanently consumed (single-use).
    - auth_version is NOT incremented — this is a new link, not a session revocation.
    """
    from app.core.config import settings

    # 1. Verify bot service secret
    expected_secret = getattr(settings, "BOT_SERVICE_SECRET", None)
    if (
        not expected_secret
        or not x_bot_service_secret
        or not secrets_module.compare_digest(x_bot_service_secret.strip(), expected_secret.strip())
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid or missing bot service credentials")

    # 2. Require Telegram user ID
    if not x_telegram_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="X-Telegram-User-Id header is required")

    telegram_id_str = str(x_telegram_user_id).strip()
    now = datetime.now(timezone.utc)

    # 3. Look up and validate the token
    tok_stmt = select(ExpertLinkToken).where(
        ExpertLinkToken.token == token.strip()
    ).options(selectinload(ExpertLinkToken.user))
    tok_res = await db.execute(tok_stmt)
    link_token = tok_res.scalars().first()

    if not link_token:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="ቶከኑ አልተገኘም ወይም ትክክለኛ አይደለም")

    if link_token.consumed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="ቶከኑ አስቀድሞ ጥቅም ላይ ውሏል")

    if link_token.expires_at.tzinfo is None:
        # SQLite stores timestamps without timezone; treat as UTC
        from datetime import timezone as _tz
        expires_at_aware = link_token.expires_at.replace(tzinfo=_tz.utc)
    else:
        expires_at_aware = link_token.expires_at

    if expires_at_aware < now:
        raise HTTPException(status_code=status.HTTP_410_GONE,
                            detail="ቶከኑ ጊዜው አልፎበታል። አስተዳዳሪዎን አዲስ ቶከን እንዲያወጣልዎ ይጠይቁ።")

    target_user = link_token.user
    if not target_user or not target_user.is_active or target_user.account_status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="ተጠቃሚ መለያ አልተገኘም ወይም ንቁ አይደለም")

    if target_user.telegram_user_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="ይህ መለያ ቀደም ሲሎ ቴሌግራም ተሳስሯል")

    # 4. Ensure the Telegram ID is not already used by another account
    existing_stmt = select(User).where(User.telegram_user_id == telegram_id_str)
    existing_res = await db.execute(existing_stmt)
    if existing_res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="ይህ ቴሌግራም ቁጥር ቀደም ሲሎ ሌላ መለያ ጋር ተሳስሯል",
        )

    # 5. Bind the Telegram ID and consume the token
    target_user.telegram_user_id = telegram_id_str
    link_token.consumed_at = now
    link_token.consumed_by_telegram_id = telegram_id_str

    db.add(AuditLog(
        actor_id=target_user.id,
        action="EXPERT_TELEGRAM_LINKED",
        entity_type="User",
        entity_id=target_user.id,
        new_values={
            "token_prefix": token.strip()[:8] + "…",
            "linked_at": now.isoformat(),
        },
    ))
    await db.commit()

    return {
        "linked": True,
        "user_id": target_user.id,
        "full_name": target_user.full_name,
        "message": (
            "✅ <b>ቴሌግራም መለያዎ በተሳካ ሁኔታ ተሳስሯል።</b>\n\n"
            "ከእዚህ ጊዜ ጀምሮ ጥያቄ ምደባ ማስታወቂያዎችን ቴሌግራም ላይ ይቀበላሉ።"
        ),
    }
