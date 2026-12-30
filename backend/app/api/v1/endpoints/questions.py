from typing import List, Optional
import secrets
import jwt
from fastapi import APIRouter, Depends, HTTPException, status, Query, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.core.config import settings
from app.models.models import (
    Question,
    User,
    Assignment,
    Answer,
    AuditLog,
    ExpertProfile,
    Role,
    UserRole,
    Department,
)
from app.schemas.schemas import (
    QuestionResponse,
    QuestionCreate,
    QuestionClassificationUpdate,
    QuestionStatusUpdate,
)
from app.core.permissions import (
    get_current_active_user,
    require_roles,
    get_user_department_ids,
    has_department_access,
)
from app.services.pdf_service import generate_qa_pdf
from app.services.question_service import (
    create_question,
    validate_status_transition,
)

router = APIRouter()


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def submit_question(
    q_in: QuestionCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    question = await create_question(
        session=db,
        sender_id=current_user.id,
        question_text=q_in.question_text,
        question_type=q_in.question_type,
        attachment_ref=q_in.attachment_reference,
        topic_hint=q_in.topic_hint,
        primary_department_id=q_in.primary_department_id,
    )
    return await get_question_by_id(question.id, current_user, db)


async def verify_bot_service_secret(
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret")
) -> bool:
    expected_secret = getattr(settings, "BOT_SERVICE_SECRET", None)
    if not expected_secret or not x_bot_service_secret or not secrets.compare_digest(x_bot_service_secret.strip(), expected_secret.strip()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bot service credentials",
        )
    return True


DEPARTMENT_TAG_MAP = {
    "faith": "ዕቅበተ እምነት",
    "ዕቅበተ እምነት": "ዕቅበተ እምነት",
    "psychology": "Psychology",
    "Psychology": "Psychology",
    "life": "የሕይወት",
    "የሕይወት": "የሕይወት",
}


@router.post("/telegram", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def submit_telegram_question(
    q_in: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_bot_service_secret),
):
    """Allows the authenticated Telegram Bot service to submit a question on behalf of a sender."""
    if not q_in.sender_telegram_id:
        raise HTTPException(status_code=400, detail="Telegram user ID is required")

    stmt = select(User).where(User.telegram_user_id == str(q_in.sender_telegram_id))
    res = await db.execute(stmt)
    sender = res.scalars().first()
    if not sender:
        sender = User(
            full_name="ቴሌግራም ተጠቃሚ",
            telegram_user_id=str(q_in.sender_telegram_id),
            account_status="ACTIVE",
            is_active=True,
            language="am",
        )
        db.add(sender)
        await db.flush()

        role_stmt = select(Role).where(Role.role_name == "QUESTION_SENDER")
        role_res = await db.execute(role_stmt)
        role = role_res.scalars().first()
        if role:
            ur = UserRole(user_id=sender.id, role_id=role.id)
            db.add(ur)
            await db.flush()

    resolved_department_id = q_in.primary_department_id
    if not resolved_department_id and q_in.topic_hint:
        mapped_name = DEPARTMENT_TAG_MAP.get(q_in.topic_hint.strip())
        if mapped_name:
            dept_stmt = select(Department).where(
                Department.name_am == mapped_name,
                Department.is_active == True,
            )
            dept_res = await db.execute(dept_stmt)
            dept = dept_res.scalars().first()
            if dept:
                resolved_department_id = dept.id

    if not resolved_department_id:
        raise HTTPException(
            status_code=400,
            detail="እባክዎ መጀመሪያ ዘርፍ ይምረጡ (Please select a department first)",
        )

    question = await create_question(
        session=db,
        sender_id=sender.id,
        question_text=q_in.question_text,
        question_type=q_in.question_type,
        attachment_ref=q_in.attachment_reference,
        topic_hint=q_in.topic_hint,
        primary_department_id=resolved_department_id,
        telegram_update_id=q_in.telegram_update_id,
    )
    return await get_question_by_id(question.id, sender, db)


@router.get("/telegram/my", response_model=List[QuestionResponse])
async def get_my_telegram_questions(
    limit: int = Query(10, ge=1, le=25),
    offset: int = Query(0, ge=0),
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret"),
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    db: AsyncSession = Depends(get_db),
):
    """Bot-only: returns a sender's own questions. Auth: X-Bot-Service-Secret + X-Telegram-User-Id."""
    expected_secret = getattr(settings, "BOT_SERVICE_SECRET", None)
    if not expected_secret or not x_bot_service_secret or not secrets.compare_digest(x_bot_service_secret.strip(), expected_secret.strip()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing bot service credentials")
    if not x_telegram_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-Telegram-User-Id header is required")

    telegram_id_str = str(x_telegram_user_id).strip()
    user_stmt = select(User).where(User.telegram_user_id == telegram_id_str)
    user_res = await db.execute(user_stmt)
    sender = user_res.scalars().first()
    if not sender:
        return []

    stmt = (
        select(Question)
        .where(Question.sender_id == sender.id)
        .options(
            selectinload(Question.sender),
            selectinload(Question.primary_department),
            selectinload(Question.approved_specialization),
            selectinload(Question.assignments).selectinload(Assignment.expert).selectinload(ExpertProfile.user),
            selectinload(Question.answers).selectinload(Answer.expert).selectinload(ExpertProfile.user),
        )
        .order_by(desc(Question.created_at))
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(stmt)
    questions = result.scalars().all()
    return [_format_question_response(q) for q in questions]


@router.get("/ticket/{ticket_number}", response_model=QuestionResponse)
async def get_question_by_ticket_number(
    ticket_number: str,
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret"),
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Question)
        .where(Question.ticket_number == ticket_number.strip().upper())
        .execution_options(populate_existing=True)
        .options(
            selectinload(Question.sender),
            selectinload(Question.primary_department),
            selectinload(Question.approved_specialization),
            selectinload(Question.assignments).selectinload(Assignment.expert).selectinload(ExpertProfile.user),
            selectinload(Question.answers).selectinload(Answer.expert).selectinload(ExpertProfile.user),
        )
    )
    result = await db.execute(stmt)
    question = result.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ይህ የጥያቄ ቁጥር አልተገኘም")

    expected_secret = getattr(settings, "BOT_SERVICE_SECRET", None)
    if x_bot_service_secret is not None:
        if not expected_secret or not secrets.compare_digest(x_bot_service_secret.strip(), expected_secret.strip()):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing bot service credentials")
        if not x_telegram_user_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-Telegram-User-Id header is required for bot ticket lookup")
        if not question.sender or str(question.sender.telegram_user_id) != str(x_telegram_user_id).strip():
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ይህ ጥያቄ የእርስዎ አይደለም፤ የሌላ ተጠቃሚ ጥያቄ የማየት ፈቃድ የለዎትም")
    elif authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            user_id = payload.get("sub")
            token_version = payload.get("ver")
            if not user_id or type(token_version) is not int or token_version < 1:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        user_stmt = select(User).options(selectinload(User.roles).selectinload(UserRole.role)).where(User.id == user_id)
        user_res = await db.execute(user_stmt)
        user = user_res.scalars().first()
        if (
            not user
            or not user.is_active
            or user.account_status != "ACTIVE"
            or token_version != user.auth_version
        ):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

        user_roles = [ur.role.role_name for ur in user.roles if ur.role]
        if "SUPER_ADMIN" not in user_roles and "SUB_ADMIN" not in user_roles:
            if "DEPARTMENT_HEAD" in user_roles or "DEPUTY_HEAD" in user_roles:
                user_depts = get_user_department_ids(user)
                if question.primary_department_id not in user_depts:
                    raise HTTPException(status_code=403, detail="ይህን ጥያቄ የማየት ፈቃድ የለዎትም")
            elif "EXPERT" in user_roles:
                is_assigned = any(a.expert.user_id == user.id for a in question.assignments if a.expert)
                if not is_assigned:
                    raise HTTPException(status_code=403, detail="ይህ ጥያቄ ለእርስዎ አልተመደበም")
            else:
                if question.sender_id != user.id:
                    raise HTTPException(status_code=403, detail="የሌላ ተጠቃሚ ጥያቄ የማየት ፈቃድ የለዎትም")
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    if question.status == "ARCHIVED":
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    return _format_question_response(question)


@router.get("", response_model=List[QuestionResponse])
async def list_questions(
    status_filter: Optional[str] = Query(None, alias="status"),
    department_id: Optional[str] = Query(None),
    urgency: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Question)
        .options(
            selectinload(Question.sender),
            selectinload(Question.primary_department),
            selectinload(Question.approved_specialization),
            selectinload(Question.assignments).selectinload(Assignment.expert).selectinload(ExpertProfile.user),
            selectinload(Question.answers),
        )
        .order_by(desc(Question.created_at))
    )

    user_roles = [ur.role.role_name for ur in current_user.roles if ur.role]
    if "SUPER_ADMIN" in user_roles or "SUB_ADMIN" in user_roles:
        pass
    elif "DEPARTMENT_HEAD" in user_roles or "DEPUTY_HEAD" in user_roles:
        user_depts = get_user_department_ids(current_user)
        stmt = stmt.where(Question.primary_department_id.in_(user_depts))
    elif "EXPERT" in user_roles:
        if current_user.expert_profile:
            expert_id = current_user.expert_profile.id
            stmt = stmt.join(Assignment, Assignment.question_id == Question.id).where(Assignment.expert_id == expert_id)
        else:
            return []
    else:
        stmt = stmt.where(Question.sender_id == current_user.id)

    if status_filter:
        stmt = stmt.where(Question.status == status_filter)
    elif not (include_archived and ("SUPER_ADMIN" in user_roles or "SUB_ADMIN" in user_roles)):
        stmt = stmt.where(Question.status != "ARCHIVED")
    if department_id:
        stmt = stmt.where(Question.primary_department_id == department_id)
    if urgency:
        stmt = stmt.where(Question.urgency_level == urgency)

    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    questions = result.scalars().all()
    return [_format_question_response(q) for q in questions]


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_question_by_id(question_id, current_user, db)


@router.put("/{question_id}/classify", response_model=QuestionResponse)
async def classify_question(
    question_id: str,
    class_in: QuestionClassificationUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Human classification: an Admin or Sub Admin sets the department,
    specialization, urgency, and confidentiality for a question.
    This advances the question from NEW to WAITING_DEPARTMENT.
    """
    stmt = (
        select(Question)
        .where(Question.id == question_id)
        .options(
            selectinload(Question.sender),
            selectinload(Question.primary_department),
            selectinload(Question.approved_specialization),
            selectinload(Question.assignments),
            selectinload(Question.answers),
        )
    )
    result = await db.execute(stmt)
    question = result.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    prev_values = {
        "primary_department_id": question.primary_department_id,
        "approved_specialization_id": question.approved_specialization_id,
        "urgency_level": question.urgency_level,
        "confidentiality_level": question.confidentiality_level,
        "status": question.status,
    }

    question.primary_department_id = class_in.primary_department_id
    question.secondary_department_id = class_in.secondary_department_id
    question.approved_specialization_id = class_in.approved_specialization_id
    if class_in.urgency_level:
        question.urgency_level = class_in.urgency_level
    if class_in.confidentiality_level:
        question.confidentiality_level = class_in.confidentiality_level

    # Update is_sensitive based on the human-set confidentiality level
    question.is_sensitive = question.confidentiality_level in (
        "SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"
    ) or question.urgency_level in ("EMERGENCY", "CRITICAL")

    question.status = "WAITING_DEPARTMENT"

    audit = AuditLog(
        actor_id=current_user.id,
        action="QUESTION_CLASSIFIED",
        entity_type="Question",
        entity_id=question.id,
        previous_values=prev_values,
        new_values={
            "primary_department_id": question.primary_department_id,
            "approved_specialization_id": question.approved_specialization_id,
            "urgency_level": question.urgency_level,
            "confidentiality_level": question.confidentiality_level,
            "is_sensitive": question.is_sensitive,
            "status": question.status,
        },
    )
    db.add(audit)

    await db.commit()
    await db.refresh(question)
    return await get_question_by_id(question.id, current_user, db)


@router.put("/{question_id}/status", response_model=QuestionResponse)
async def update_question_status(
    question_id: str,
    status_in: QuestionStatusUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Question).where(Question.id == question_id)
    result = await db.execute(stmt)
    question = result.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    if not has_department_access(current_user, question.primary_department_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="በዚህ ዘርፍ ጥያቄ ላይ የሁኔታ ለውጥ የማድረግ ፈቃድ የለዎትም")

    if not validate_status_transition(question.status, status_in.status):
        raise HTTPException(status_code=400, detail=f"ከ '{question.status}' ወደ '{status_in.status}' የሚደረግ የሁኔታ ለውጥ አይፈቀድም")

    prev_status = question.status
    question.status = status_in.status

    audit = AuditLog(
        actor_id=current_user.id,
        action="QUESTION_STATUS_UPDATED",
        entity_type="Question",
        entity_id=question.id,
        previous_values={"status": prev_status},
        new_values={"status": question.status, "reason": status_in.reason},
    )
    db.add(audit)
    await db.commit()
    return await get_question_by_id(question.id, current_user, db)


async def get_question_by_id(question_id: str, current_user: User, db: AsyncSession) -> QuestionResponse:
    stmt = (
        select(Question)
        .where(Question.id == question_id)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Question.sender),
            selectinload(Question.primary_department),
            selectinload(Question.approved_specialization),
            selectinload(Question.assignments).selectinload(Assignment.expert).selectinload(ExpertProfile.user),
            selectinload(Question.answers).selectinload(Answer.expert).selectinload(ExpertProfile.user),
        )
    )
    result = await db.execute(stmt)
    question = result.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    user_roles = [ur.role.role_name for ur in current_user.roles if ur.role]
    if "SUPER_ADMIN" not in user_roles and "SUB_ADMIN" not in user_roles:
        if "DEPARTMENT_HEAD" in user_roles or "DEPUTY_HEAD" in user_roles:
            user_depts = get_user_department_ids(current_user)
            if question.primary_department_id not in user_depts:
                raise HTTPException(status_code=403, detail="ይህን ጥያቄ የማየት ፈቃድ የለዎትም")
        elif "EXPERT" in user_roles:
            is_assigned = any(a.expert.user_id == current_user.id for a in question.assignments if a.expert)
            if not is_assigned:
                raise HTTPException(status_code=403, detail="ይህ ጥያቄ ለእርስዎ አልተመደበም")
        else:
            if question.sender_id != current_user.id:
                raise HTTPException(status_code=403, detail="የሌላ ተጠቃሚ ጥያቄ የማየት ፈቃድ የለዎትም")

    if question.status == "ARCHIVED":
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    return _format_question_response(question)


def _format_question_response(q: Question) -> QuestionResponse:
    curr_assign = None
    if q.assignments:
        latest_assign = q.assignments[-1]
        curr_assign = {
            "id": latest_assign.id,
            "question_id": latest_assign.question_id,
            "expert_id": latest_assign.expert_id,
            "expert_name": latest_assign.expert.user.full_name if latest_assign.expert and latest_assign.expert.user else None,
            "assigned_by": latest_assign.assigned_by,
            "assignment_method": latest_assign.assignment_method,
            "assignment_status": latest_assign.assignment_status,
            "decline_reason": latest_assign.decline_reason,
            "accepted_at": latest_assign.accepted_at,
            "completed_at": latest_assign.completed_at,
            "created_at": latest_assign.created_at,
        }

    curr_answer = None
    if q.answers:
        latest_ans = q.answers[-1]
        curr_answer = {
            "id": latest_ans.id,
            "question_id": latest_ans.question_id,
            "expert_id": latest_ans.expert_id,
            "answer_text": latest_ans.answer_text,
            "answer_status": latest_ans.answer_status,
            "submitted_at": latest_ans.submitted_at,
            "sent_at": latest_ans.sent_at,
            "delivery_status": getattr(latest_ans, "delivery_status", None) or "PENDING",
            "created_at": latest_ans.created_at,
        }

    sanitized_attachment = None
    if q.attachment_reference:
        if q.question_type == "VOICE":
            sanitized_attachment = "voice_note"
        elif q.question_type == "DOCUMENT":
            sanitized_attachment = "document_file"
        else:
            sanitized_attachment = "attached_file"

    return QuestionResponse(
        id=q.id,
        ticket_number=q.ticket_number,
        question_text=q.question_text,
        question_type=q.question_type,
        attachment_reference=sanitized_attachment,
        primary_department_id=q.primary_department_id,
        primary_department_name=q.primary_department.name_am if q.primary_department else None,
        secondary_department_id=q.secondary_department_id,
        approved_specialization_id=q.approved_specialization_id,
        approved_specialization_name=q.approved_specialization.name_am if q.approved_specialization else None,
        urgency_level=q.urgency_level,
        confidentiality_level=q.confidentiality_level,
        status=q.status,
        created_at=q.created_at,
        updated_at=q.updated_at,
        current_assignment=curr_assign,
        current_answer=curr_answer,
    )


class BulkDeleteRequest(BaseModel):
    question_ids: List[str]


class ExportPDFRequest(BaseModel):
    question_ids: Optional[List[str]] = None
    department_id: Optional[str] = None


@router.delete("/{question_id}")
async def archive_question(
    question_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete (archive) a question. Restricted to Super Admin and Sub Admin."""
    res = await db.execute(select(Question).where(Question.id == question_id))
    question = res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    prev_status = question.status
    question.status = "ARCHIVED"
    db.add(AuditLog(
        actor_id=current_user.id,
        action="QUESTION_ARCHIVED",
        entity_type="QUESTION",
        entity_id=question.id,
        previous_values={"status": prev_status},
        new_values={"status": "ARCHIVED"},
    ))
    await db.commit()
    return {"status": "archived", "id": question_id}


@router.post("/bulk-delete")
async def bulk_archive_questions(
    payload: BulkDeleteRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete (archive) multiple questions. Restricted to Super Admin and Sub Admin."""
    if not payload.question_ids:
        return {"archived_count": 0}

    res = await db.execute(select(Question).where(Question.id.in_(payload.question_ids)))
    questions = res.scalars().all()
    archived_count = 0
    for q in questions:
        if q.status != "ARCHIVED":
            prev_status = q.status
            q.status = "ARCHIVED"
            db.add(AuditLog(
                actor_id=current_user.id,
                action="QUESTION_ARCHIVED",
                entity_type="QUESTION",
                entity_id=q.id,
                previous_values={"status": prev_status},
                new_values={"status": "ARCHIVED"},
            ))
            archived_count += 1
    await db.commit()
    return {"archived_count": archived_count}


@router.post("/export-pdf")
async def export_questions_pdf(
    payload: ExportPDFRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    """
    Export questions and answers as a formatted PDF document.
    Department Heads can only export questions belonging to their own department(s).
    """
    user_roles = [ur.role.role_name for ur in current_user.roles if ur.role]
    is_admin = "SUPER_ADMIN" in user_roles or "SUB_ADMIN" in user_roles
    user_depts = get_user_department_ids(current_user)

    stmt = (
        select(Question)
        .where(Question.status != "ARCHIVED")
        .options(
            selectinload(Question.primary_department),
            selectinload(Question.answers).selectinload(Answer.expert).selectinload(ExpertProfile.user),
        )
        .order_by(desc(Question.created_at))
    )

    if payload.question_ids:
        stmt = stmt.where(Question.id.in_(payload.question_ids))

    if payload.department_id:
        if not is_admin and payload.department_id not in user_depts:
            raise HTTPException(status_code=403, detail="የሌላ ዘርፍ ጥያቄዎችን ወደ PDF የመላክ ፈቃድ የለዎትም")
        stmt = stmt.where(Question.primary_department_id == payload.department_id)
    elif not is_admin:
        if not user_depts:
            raise HTTPException(status_code=403, detail="ምንም ዘርፍ አልተመደበልዎትም")
        stmt = stmt.where(Question.primary_department_id.in_(user_depts))

    res = await db.execute(stmt)
    questions = res.scalars().all()

    if not is_admin:
        for q in questions:
            if q.primary_department_id not in user_depts:
                raise HTTPException(status_code=403, detail="የሌላ ዘርፍ ጥያቄዎችን ወደ PDF የመላክ ፈቃድ የለዎትም")

    if not questions:
        raise HTTPException(status_code=404, detail="ለPDF ህትመት የሚሆን ጥያቄ አልተገኘም")

    dept_name = questions[0].primary_department.name_am if questions[0].primary_department else "Emmaus"
    entries = []
    for q in questions:
        latest_ans = q.answers[-1] if q.answers else None
        expert_name = (
            latest_ans.expert.user.full_name
            if latest_ans and latest_ans.expert and latest_ans.expert.user
            else None
        )
        entries.append({
            "ticket_number": q.ticket_number,
            "department_name": q.primary_department.name_am if q.primary_department else dept_name,
            "submitted_at": str(q.created_at)[:16] if q.created_at else "—",
            "question_text": q.question_text,
            "answer_text": latest_ans.answer_text if latest_ans else None,
            "expert_name": expert_name,
            "answered_at": str(latest_ans.submitted_at or latest_ans.created_at)[:16] if latest_ans else None,
        })

    pdf_bytes = generate_qa_pdf(department_name=dept_name, entries=entries)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="emmaus-qa-export.pdf"'},
    )
