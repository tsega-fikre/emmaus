"""
Question service — human-operated workflow only.

Questions are created with status NEW and no automated classification.
All decisions about department, priority, sensitivity, and expert assignment
are made by authorized human users (Admin, Sub Admin, Department Head).

There is no AI, no automated classification, no rule engine, and
no automated triage in this service.
"""
import random
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import (
    Question,
    AuditLog,
)


# ---------------------------------------------------------------------------
# Status state machine
# All transitions must be initiated by an authorized human action.
# ---------------------------------------------------------------------------
VALID_TRANSITIONS = {
    "NEW": ["WAITING_DEPARTMENT", "CLOSED"],
    "WAITING_DEPARTMENT": ["WAITING_EXPERT", "ESCALATED", "CLOSED"],
    "WAITING_EXPERT": ["ASSIGNED", "ESCALATED", "CLOSED"],
    "ASSIGNED": ["IN_PROGRESS", "WAITING_EXPERT", "REASSIGNED"],
    "IN_PROGRESS": ["ANSWER_REVIEW", "COMPLETED", "REASSIGNED"],
    "ANSWER_REVIEW": ["COMPLETED", "IN_PROGRESS", "REASSIGNED"],
    "COMPLETED": ["CLOSED"],
    "REASSIGNED": ["WAITING_EXPERT", "ASSIGNED"],
    "ESCALATED": ["WAITING_DEPARTMENT", "WAITING_EXPERT", "CLOSED"],
    "CLOSED": [],
}


def generate_ticket_number() -> str:
    """Generate a unique ticket number. Uniqueness is enforced by DB constraint."""
    year = datetime.now(timezone.utc).year
    rand_suffix = random.randint(10000, 99999)
    return f"TKT-{year}-{rand_suffix}"


async def create_question(
    session: AsyncSession,
    sender_id: str,
    question_text: str,
    question_type: str = "TEXT",
    attachment_ref: Optional[str] = None,
    topic_hint: Optional[str] = None,
    primary_department_id: Optional[str] = None,
    telegram_update_id: Optional[int] = None,
) -> Question:
    """
    Save a new question. The question enters with status NEW and no
    automated classification. An Admin, Sub Admin, or Department Head
    reviews the question and manually sets the department, priority,
    confidentiality, and expert assignment.

    If the sender selected a topic button in the bot, topic_hint carries
    the topic code. The dashboard displays this hint to help human reviewers;
    it is advisory only and does not set the department automatically.

    If primary_department_id is supplied (e.g. by an admin creating
    a question directly), it is recorded and status is set to
    WAITING_EXPERT so the department head can assign immediately.
    """
    ticket_number = generate_ticket_number()

    # Determine initial status
    if primary_department_id:
        initial_status = "WAITING_EXPERT"
    else:
        initial_status = "NEW"

    question = Question(
        ticket_number=ticket_number,
        sender_id=sender_id,
        question_text=question_text,
        question_type=question_type,
        attachment_reference=attachment_ref,
        primary_department_id=primary_department_id,
        status=initial_status,
        telegram_update_id=telegram_update_id,
        # topic_hint is stored in the audit log for human reference;
        # the question itself carries no auto-assigned properties.
    )
    session.add(question)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        if telegram_update_id is not None:
            existing_res = await session.execute(
                select(Question).where(Question.telegram_update_id == telegram_update_id)
            )
            existing = existing_res.scalars().first()
            if existing is not None:
                return existing
        raise

    audit = AuditLog(
        actor_id=sender_id,
        action="QUESTION_SUBMITTED",
        entity_type="Question",
        entity_id=question.id,
        new_values={
            "ticket_number": ticket_number,
            "status": initial_status,
            "topic_hint": topic_hint,
            "primary_department_id": primary_department_id,
        },
    )
    session.add(audit)

    await session.commit()
    await session.refresh(question)
    return question


def validate_status_transition(current_status: str, new_status: str) -> bool:
    """Returns True if the transition is permitted by the state machine."""
    allowed = VALID_TRANSITIONS.get(current_status, [])
    return new_status in allowed
