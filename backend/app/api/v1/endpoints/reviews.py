import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import (
    AnswerReview,
    Answer,
    Question,
    User,
    AuditLog,
    Notification,
)
from app.schemas.schemas import ReviewCreate, ReviewResponse
from app.core.permissions import require_roles, has_department_access

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/answer/{answer_id}", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def review_answer(
    answer_id: str,
    rev_in: ReviewCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Answer)
        .where(Answer.id == answer_id)
        .options(
            selectinload(Answer.question).selectinload(Question.sender),
            selectinload(Answer.question).selectinload(Question.primary_department),
        )
    )
    result = await db.execute(stmt)
    answer = result.scalars().first()
    if not answer:
        raise HTTPException(status_code=404, detail="የመልስ ረቂቁ አልተገኘም")

    question = answer.question
    if not has_department_access(current_user, question.primary_department_id):
        raise HTTPException(status_code=403, detail="በዚህ ዘርፍ መልስ የመገምገም ፈቃድ የለዎትም")

    now = datetime.now(timezone.utc)
    review = AnswerReview(
        answer_id=answer_id,
        reviewer_id=current_user.id,
        review_decision=rev_in.review_decision,
        review_comment=rev_in.review_comment,
        reviewed_at=now,
    )
    db.add(review)

    # Initialise before the branching block so it is always defined.
    _review_celery_dispatch: Optional[dict] = None

    if rev_in.review_decision == "APPROVED":
        answer.answer_status = "APPROVED"
        # Approval must not mean delivery: sent_at is set only after confirmed Telegram delivery
        question.status = "COMPLETED"

        # Notify sender
        notif = Notification(
            recipient_id=question.sender_id,
            question_id=question.id,
            notification_type="ANSWER_READY",
            message=f"ለጥያቄዎ ({question.ticket_number}) የተሰጠው ምላሽ በኃላፊ ተገምግሞ ጸድቋል!",
        )
        db.add(notif)

        # Capture dispatch parameters while still inside the session so they
        # survive the commit-triggered expiry.  The task is queued only after
        # the commit so the worker never races against an uncommitted row.
        if question.sender and question.sender.telegram_user_id:
            sender_lang = getattr(question.sender, "language", None) or "am"
            if sender_lang == "en":
                telegram_msg = (
                    f"<b>Ethiopian Orthodox Tewahedo Church — Expert Platform</b>\n\n"
                    f"Your question (Ticket: <code>{question.ticket_number}</code>) has been answered by an expert and approved by the Department Head:\n\n"
                    f"<b>Answer:</b>\n{answer.answer_text}\n\n"
                    f"<i>You can view your answer anytime in the bot using 'View Answer'.</i>"
                )
            elif sender_lang == "om":
                telegram_msg = (
                    f"<b>Waldaa Ortodoksii Tawaahidoo Itoophiyaa — Waltajjii Ogeessotaa</b>\n\n"
                    f"Gaaffii keessaniif (Lakkoofsa Tikeetii: <code>{question.ticket_number}</code>) deebiin ogeessaa hoogganaatiin mirkanaa'eera:\n\n"
                    f"<b>Deebii:</b>\n{answer.answer_text}\n\n"
                    f"<i>Gara fuulduraattis 'Deebii Koo Ilaali' cuqaasuun deebii keessan ilaaluu dandeessu.</i>"
                )
            else:
                telegram_msg = (
                    f"<b>የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን — የሊቃውንትና ባለሙያዎች መድረክ</b>\n\n"
                    f"ለጥያቄዎ (ቲኬት፦ <code>{question.ticket_number}</code>) የተሰጠው ምላሽ በዘርፉ ኃላፊ ተገምግሞ ጸድቋል፦\n\n"
                    f"<b>ምላሽ፦</b>\n{answer.answer_text}\n\n"
                    f"<i>በማናቸውም ጊዜ በቦቱ ላይ 'የተሰጠኝን መልስ ማየት' የሚለውን በመምረጥ መመልከት ይችላሉ።</i>"
                )
            _review_celery_dispatch = {
                "chat_id": str(question.sender.telegram_user_id),
                "message": telegram_msg,
                "answer_id": answer.id,
                "ticket_number": question.ticket_number,
            }
    elif rev_in.review_decision == "CHANGES_REQUESTED":
        answer.answer_status = "DRAFT"
        question.status = "IN_PROGRESS"
    elif rev_in.review_decision == "REJECTED":
        answer.answer_status = "REJECTED"
        question.status = "WAITING_EXPERT"

    audit = AuditLog(
        actor_id=current_user.id,
        action=f"REVIEW_{rev_in.review_decision}",
        entity_type="AnswerReview",
        entity_id=review.id,
        new_values={"decision": rev_in.review_decision, "comment": rev_in.review_comment},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(review)

    # Dispatch the Celery task only after the transaction is durably committed.
    # If dispatch fails the answer is already APPROVED/PENDING in the database,
    # so an admin can still trigger delivery via POST /answers/{id}/deliver.
    if _review_celery_dispatch:
        try:
            from app.worker import send_telegram_notification
            send_telegram_notification.delay(
                chat_id=_review_celery_dispatch["chat_id"],
                message=_review_celery_dispatch["message"],
                answer_id=_review_celery_dispatch["answer_id"],
            )
            logger.info(
                "Celery Telegram delivery task dispatched after review approval for answer_id=%s ticket=%s",
                _review_celery_dispatch["answer_id"],
                _review_celery_dispatch["ticket_number"],
            )
        except Exception as exc:
            logger.warning(
                "Could not dispatch Celery review notification for answer_id=%s: %s — "
                "answer is committed (APPROVED/PENDING); use POST /answers/%s/deliver to retry.",
                _review_celery_dispatch["answer_id"],
                exc,
                _review_celery_dispatch["answer_id"],
            )

    return ReviewResponse(
        id=review.id,
        answer_id=review.answer_id,
        reviewer_id=review.reviewer_id,
        reviewer_name=current_user.full_name,
        review_decision=review.review_decision,
        review_comment=review.review_comment,
        reviewed_at=review.reviewed_at,
    )

