from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import Question, Department, ExpertProfile, Assignment, User, UserRole
from app.core.permissions import (
    get_current_active_user,
    get_user_department_ids,
    can_view_expert_departments,
    is_super_admin,
    is_sub_admin,
    is_department_head_or_deputy,
)

router = APIRouter()


@router.get("/dashboard")
async def get_dashboard_metrics(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    is_super = is_super_admin(current_user)
    is_admin = is_super or is_sub_admin(current_user)
    is_head = is_department_head_or_deputy(current_user)
    user_depts = get_user_department_ids(current_user)

    base_q = select(func.count(Question.id))
    if not is_admin and is_head:
        base_q = base_q.where(Question.primary_department_id.in_(user_depts))

    total_q_res = await db.execute(base_q)
    total_questions = total_q_res.scalar() or 0

    # Waiting human classification/review
    pending_res = await db.execute(base_q.where(Question.status == "NEW"))
    pending_classification = pending_res.scalar() or 0

    # Waiting assignment
    unassigned_res = await db.execute(base_q.where(Question.status.in_(["WAITING_DEPARTMENT", "WAITING_EXPERT"])))
    waiting_assignment = unassigned_res.scalar() or 0

    # In progress
    progress_res = await db.execute(base_q.where(Question.status.in_(["ASSIGNED", "IN_PROGRESS"])))
    in_progress = progress_res.scalar() or 0

    # In review
    review_res = await db.execute(base_q.where(Question.status == "ANSWER_REVIEW"))
    in_review = review_res.scalar() or 0

    # Completed
    completed_res = await db.execute(base_q.where(Question.status.in_(["COMPLETED"])))
    completed = completed_res.scalar() or 0

    # Total verified experts (strictly scoped: only SUPER_ADMIN sees all; exclude deleted users)
    if is_super:
        exp_res = await db.execute(
            select(func.count(ExpertProfile.id))
            .join(User, ExpertProfile.user_id == User.id)
            .where(
                ExpertProfile.verification_status == "VERIFIED",
                User.account_status != "DELETED",
            )
        )
        total_experts = exp_res.scalar() or 0
    else:
        exp_stmt = (
            select(ExpertProfile)
            .join(User, ExpertProfile.user_id == User.id)
            .where(
                ExpertProfile.verification_status == "VERIFIED",
                User.account_status != "DELETED",
            )
            .options(selectinload(ExpertProfile.user).selectinload(User.roles))
        )
        exp_profiles = (await db.execute(exp_stmt)).scalars().all()
        total_experts = sum(
            1
            for p in exp_profiles
            if can_view_expert_departments(
                current_user,
                [ur.department_id for ur in (p.user.roles if p.user else []) if ur.department_id],
                p.user_id,
            )
        )

    # Department breakdown (scoped for department heads)
    dept_stmt = (
        select(Department.id, Department.name_am, func.count(Question.id))
        .outerjoin(Question, Question.primary_department_id == Department.id)
    )
    if not is_admin and is_head:
        dept_stmt = dept_stmt.where(Department.id.in_(user_depts))
    dept_stmt = dept_stmt.group_by(Department.id, Department.name_am)
    dept_res = await db.execute(dept_stmt)
    department_stats = [
        {"department_id": row[0], "department_name": row[1], "question_count": row[2]}
        for row in dept_res.all()
    ]

    return {
        "total_questions": total_questions,
        "pending_classification": pending_classification,
        "waiting_assignment": waiting_assignment,
        "in_progress": in_progress,
        "in_review": in_review,
        "completed": completed,
        "total_experts": total_experts,
        "department_stats": department_stats,
    }
