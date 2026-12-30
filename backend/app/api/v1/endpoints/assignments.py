from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Header
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
import secrets
from app.db.session import get_db
from app.models.models import (
    Assignment,
    Question,
    ExpertProfile,
    User,
    UserRole,
    AuditLog,
    Notification,
    Department,
)
from app.schemas.schemas import (
    AssignmentCreate,
    AssignmentResponse,
    AssignmentActionRequest,
)
from app.core.permissions import (
    get_current_active_user,
    require_roles,
    has_department_access,
    assert_can_view_expert,
    is_super_admin,
    is_sub_admin,
    is_department_head_or_deputy,
)
from app.core.config import settings
from app.services.assignment_service import assignment_service

router = APIRouter()


@router.post("", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
async def assign_expert(
    assign_in: AssignmentCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    # Fetch question
    q_stmt = select(Question).where(Question.id == assign_in.question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    # Check department access
    if not has_department_access(current_user, question.primary_department_id):
        raise HTTPException(status_code=403, detail="በዚህ ዘርፍ ጥያቄዎችን የመመደብ ፈቃድ የለዎትም")

    # Enforce Deputy Head delegation rule:
    # DEPUTY_HEAD can confirm expert assignments only if explicitly authorized or delegated
    caller_role_names = [ur.role.role_name for ur in current_user.roles if ur.role]
    is_super = "SUPER_ADMIN" in caller_role_names
    is_full_head = any(
        ur.role.role_name == "DEPARTMENT_HEAD" and ur.department_id == question.primary_department_id
        for ur in current_user.roles if ur.role
    )
    is_delegated_deputy = False
    if not is_super and not is_full_head:
        # Caller is DEPUTY_HEAD for this department
        dept_stmt = select(Department).where(Department.id == question.primary_department_id)
        dept_res = await db.execute(dept_stmt)
        dept = dept_res.scalars().first()
        if not dept or not dept.deputy_can_assign:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="የምክትል ኃላፊ የባለሙያ ድልድል ፈቃድ አልተሰጠም (Deputy Head is not authorized to assign experts without delegation)",
            )
        is_delegated_deputy = True

    # Enforce strict department-level expert visibility on assignment target
    exp_check_stmt = (
        select(ExpertProfile)
        .where(ExpertProfile.id == assign_in.expert_id)
        .options(selectinload(ExpertProfile.user).selectinload(User.roles))
    )
    exp_check_res = await db.execute(exp_check_stmt)
    target_expert = exp_check_res.scalars().first()
    if not target_expert:
        raise HTTPException(status_code=404, detail="የባለሙያ መረጃ አልተገኘም")
    target_expert_depts = [
        ur.department_id
        for ur in (target_expert.user.roles if target_expert.user else [])
        if ur.department_id
    ]
    if is_delegated_deputy:
        # Explicitly delegated DEPUTY_HEAD may assign only an expert in the question's own department
        if not question.primary_department_id or question.primary_department_id not in target_expert_depts:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="የሌላ ዘርፍ ባለሙያ መረጃ የማየት ፈቃድ የለዎትም",
            )
    else:
        assert_can_view_expert(current_user, target_expert_depts, target_expert.user_id)

    # Eligibility Check
    is_eligible, reason, snapshot = await assignment_service.verify_expert_eligibility(
        db, assign_in.expert_id, assign_in.question_id
    )
    if not is_eligible:
        raise HTTPException(status_code=400, detail=f"ባለሙያው ሊመደብ አይችልም፦ {reason}")

    # Create assignment record (never overwrite previous records)
    assignment = Assignment(
        question_id=assign_in.question_id,
        expert_id=assign_in.expert_id,
        assigned_by=current_user.id,
        assignment_method=assign_in.assignment_method,
        assignment_status="PENDING",
        eligibility_snapshot=snapshot,
    )
    db.add(assignment)

    # Advance question status
    question.status = "ASSIGNED"

    # Create notification for expert
    exp_stmt = select(ExpertProfile).where(ExpertProfile.id == assign_in.expert_id)
    exp_res = await db.execute(exp_stmt)
    expert = exp_res.scalars().first()
    if expert:
        notif = Notification(
            recipient_id=expert.user_id,
            question_id=question.id,
            notification_type="NEW_ASSIGNMENT",
            message=f"አዲስ ጥያቄ ({question.ticket_number}) ለእርስዎ ተመድቧል። እባክዎ ተመልክተው ምላሽ ይስጡ።",
        )
        db.add(notif)

    # Audit log
    audit = AuditLog(
        actor_id=current_user.id,
        action="EXPERT_ASSIGNED",
        entity_type="Assignment",
        entity_id=assignment.id,
        new_values={
            "question_id": question.id,
            "expert_id": assign_in.expert_id,
            "method": assign_in.assignment_method,
        },
    )
    db.add(audit)

    await db.commit()
    await db.refresh(assignment)

    return AssignmentResponse(
        id=assignment.id,
        question_id=assignment.question_id,
        expert_id=assignment.expert_id,
        expert_name=expert.user.full_name if expert and expert.user else None,
        assigned_by=assignment.assigned_by,
        assignment_method=assignment.assignment_method,
        assignment_status=assignment.assignment_status,
        decline_reason=assignment.decline_reason,
        accepted_at=assignment.accepted_at,
        completed_at=assignment.completed_at,
        created_at=assignment.created_at,
    )


@router.post("/{assignment_id}/respond", response_model=AssignmentResponse)
async def respond_to_assignment(
    assignment_id: str,
    action_in: AssignmentActionRequest,
    current_user: User = Depends(require_roles("EXPERT")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Assignment)
        .where(Assignment.id == assignment_id)
        .options(selectinload(Assignment.question), selectinload(Assignment.expert))
    )
    result = await db.execute(stmt)
    assignment = result.scalars().first()
    if not assignment:
        raise HTTPException(status_code=404, detail="የድልድል መረጃው አልተገኘም")

    if not current_user.expert_profile or assignment.expert_id != current_user.expert_profile.id:
        raise HTTPException(status_code=403, detail="ይህ ድልድል የእርስዎ አይደለም")

    now = datetime.now(timezone.utc)
    if action_in.action == "ACCEPT":
        assignment.assignment_status = "ACCEPTED"
        assignment.accepted_at = now
        assignment.question.status = "IN_PROGRESS"
    elif action_in.action == "DECLINE":
        assignment.assignment_status = "DECLINED"
        assignment.decline_reason = action_in.reason or "በቂ ጊዜ የለኝም"
        # Return question to department waiting pool
        assignment.question.status = "WAITING_EXPERT"
    else:
        raise HTTPException(status_code=400, detail="ትክክለኛ ያልሆነ እርምጃ")

    audit = AuditLog(
        actor_id=current_user.id,
        action=f"ASSIGNMENT_{action_in.action}",
        entity_type="Assignment",
        entity_id=assignment.id,
        new_values={"status": assignment.assignment_status, "reason": assignment.decline_reason},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(assignment)

    return AssignmentResponse(
        id=assignment.id,
        question_id=assignment.question_id,
        expert_id=assignment.expert_id,
        expert_name=current_user.full_name,
        assigned_by=assignment.assigned_by,
        assignment_method=assignment.assignment_method,
        assignment_status=assignment.assignment_status,
        decline_reason=assignment.decline_reason,
        accepted_at=assignment.accepted_at,
        completed_at=assignment.completed_at,
        created_at=assignment.created_at,
    )


@router.get("/question/{question_id}", response_model=List[AssignmentResponse])
async def get_assignments_for_question(
    question_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD", "EXPERT")),
    db: AsyncSession = Depends(get_db),
):
    """List all assignment records for a question (most recent first)."""
    q_stmt = select(Question).where(Question.id == question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    if not is_super_admin(current_user):
        if is_department_head_or_deputy(current_user):
            if not has_department_access(current_user, question.primary_department_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="የሌላ ዘርፍ የድልድል መረጃ የማየት ፈቃድ የለዎትም",
                )
        elif not is_sub_admin(current_user):
            pass  # EXPERT check handled below / preserves existing expert assignment view
        else:
            # SUB_ADMIN does not get automatic cross-department expert info via assignments
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="የሌላ ዘርፍ የድልድል መረጃ የማየት ፈቃድ የለዎትም",
            )

    stmt = (
        select(Assignment)
        .where(Assignment.question_id == question_id)
        .options(selectinload(Assignment.expert).selectinload(ExpertProfile.user))
        .order_by(desc(Assignment.created_at))
    )
    result = await db.execute(stmt)
    assignments = result.scalars().all()

    # For DEPUTY_HEAD / ordinary EXPERT (not SUPER_ADMIN or matching DEPARTMENT_HEAD),
    # only return assignments that belong to the caller themselves.
    caller_is_super = is_super_admin(current_user)
    caller_is_dept_head = any(
        ur.role.role_name == "DEPARTMENT_HEAD" and ur.department_id == question.primary_department_id
        for ur in current_user.roles if ur.role
    )
    if not caller_is_super and not caller_is_dept_head:
        my_expert_id = current_user.expert_profile.id if current_user.expert_profile else None
        assignments = [a for a in assignments if my_expert_id and a.expert_id == my_expert_id]

    resp = []
    for a in assignments:
        expert_name = None
        if a.expert and a.expert.user:
            expert_name = a.expert.user.full_name
        resp.append(AssignmentResponse(
            id=a.id,
            question_id=a.question_id,
            expert_id=a.expert_id,
            expert_name=expert_name,
            assigned_by=a.assigned_by,
            assignment_method=a.assignment_method,
            assignment_status=a.assignment_status,
            decline_reason=a.decline_reason,
            accepted_at=a.accepted_at,
            completed_at=a.completed_at,
            created_at=a.created_at,
        ))
    return resp



@router.post("/{assignment_id}/telegram-respond", response_model=AssignmentResponse)
async def telegram_respond_to_assignment(
    assignment_id: str,
    action_in: AssignmentActionRequest,
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret"),
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    db: AsyncSession = Depends(get_db),
):
    """
    Bot-only endpoint: allows the Telegram bot service to accept or decline an
    assignment on behalf of an expert identified by their Telegram user ID.

    Authentication: X-Bot-Service-Secret (shared internal secret) +
                    X-Telegram-User-Id (expert's Telegram numeric ID).

    Security model mirrors the ticket-lookup endpoint:
    - Bot service secret verified with constant-time compare.
    - Expert ownership verified: the assignment must belong to the expert whose
      Telegram ID matches X-Telegram-User-Id.
    - Telegram IDs are never returned in the response.
    """
    # 1. Verify bot service secret
    expected_secret = getattr(settings, "BOT_SERVICE_SECRET", None)
    if (
        not expected_secret
        or not x_bot_service_secret
        or not secrets.compare_digest(x_bot_service_secret.strip(), expected_secret.strip())
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bot service credentials",
        )

    # 2. Require Telegram user ID
    if not x_telegram_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Telegram-User-Id header is required",
        )

    telegram_id_str = str(x_telegram_user_id).strip()

    # 3. Resolve the expert's user record from their Telegram ID
    user_stmt = select(User).where(User.telegram_user_id == telegram_id_str).options(
        selectinload(User.roles).selectinload(UserRole.role),
        selectinload(User.expert_profile),
    )
    user_res = await db.execute(user_stmt)
    expert_user = user_res.scalars().first()
    if not expert_user or not expert_user.is_active or expert_user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expert user not found or inactive",
        )

    # Verify the user actually has the EXPERT role and a verified profile
    user_role_names = [ur.role.role_name for ur in expert_user.roles if ur.role]
    if "EXPERT" not in user_role_names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ይህ ቴሌግራም ተጠቃሚ የባለሙያ ሚና አልተሰጠውም",
        )
    if not expert_user.expert_profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ለዚህ ተጠቃሚ የባለሙያ መገለጫ አልተፈጠረም",
        )
    if expert_user.expert_profile.verification_status != "VERIFIED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ያልተረጋገጠ ባለሙያ ምደባ ምላሽ ሊሰጥ አይችልም",
        )

    # 4. Load the assignment
    stmt = (
        select(Assignment)
        .where(Assignment.id == assignment_id)
        .options(selectinload(Assignment.question), selectinload(Assignment.expert).selectinload(ExpertProfile.user))
    )
    result = await db.execute(stmt)
    assignment = result.scalars().first()
    if not assignment:
        raise HTTPException(status_code=404, detail="የድልድል መረጃው አልተገኘም")

    # 5. Verify the assignment belongs to this expert
    if not assignment.expert or assignment.expert.user_id != expert_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ይህ ድልድል ለዚህ ባለሙያ አይደለም",
        )

    # 6. Guard against double-responding
    if assignment.assignment_status not in ("PENDING",):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"ይህ ድልድል ቀደም ሲሎ ምላሽ ተሰጥቶበታል (ሁኔታ፦ {assignment.assignment_status})",
        )

    # 7. Apply the action
    now = datetime.now(timezone.utc)
    if action_in.action == "ACCEPT":
        assignment.assignment_status = "ACCEPTED"
        assignment.accepted_at = now
        assignment.question.status = "IN_PROGRESS"
    elif action_in.action == "DECLINE":
        assignment.assignment_status = "DECLINED"
        assignment.decline_reason = action_in.reason or "በቂ ጊዜ የለኝም"
        assignment.question.status = "WAITING_EXPERT"
    else:
        raise HTTPException(status_code=400, detail="ትክክለኛ ያልሆነ እርምጃ")

    audit = AuditLog(
        actor_id=expert_user.id,
        action=f"ASSIGNMENT_{action_in.action}_VIA_BOT",
        entity_type="Assignment",
        entity_id=assignment.id,
        new_values={
            "status": assignment.assignment_status,
            "reason": assignment.decline_reason,
            "source": "telegram_bot",
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(assignment)

    return AssignmentResponse(
        id=assignment.id,
        question_id=assignment.question_id,
        expert_id=assignment.expert_id,
        expert_name=expert_user.full_name,
        assigned_by=assignment.assigned_by,
        assignment_method=assignment.assignment_method,
        assignment_status=assignment.assignment_status,
        decline_reason=assignment.decline_reason,
        accepted_at=assignment.accepted_at,
        completed_at=assignment.completed_at,
        created_at=assignment.created_at,
    )
