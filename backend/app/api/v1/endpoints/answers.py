from datetime import datetime, timezone
from typing import List, Optional
import logging
import uuid
import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc, update, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import (
    Answer,
    Question,
    ExpertProfile,
    User,
    AuditLog,
    Notification,
    SystemSetting,
    Assignment,
)
from app.schemas.schemas import AnswerCreate, AnswerResponse, AnswerDeliveryRequest, AnswerDeliveryResponse
from app.core.permissions import (
    get_current_active_user,
    require_roles,
    has_department_access,
    is_super_admin,
    is_department_head,
    get_department_head_dept_ids,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("", response_model=AnswerResponse, status_code=status.HTTP_201_CREATED)
async def draft_or_submit_answer(
    ans_in: AnswerCreate,
    current_user: User = Depends(require_roles("EXPERT")),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.expert_profile:
        raise HTTPException(status_code=403, detail="የባለሙያ መገለጫ አልተገኘም")

    expert_id = current_user.expert_profile.id

    # Verify question existence and state
    q_stmt = select(Question).where(Question.id == ans_in.question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    # Check if expert has an active assignment for this question
    my_assign_stmt = select(Assignment).where(
        Assignment.question_id == ans_in.question_id,
        Assignment.expert_id == expert_id,
        Assignment.assignment_status.in_(["ACCEPTED", "PENDING", "COMPLETED"]),
    )
    my_assign_res = await db.execute(my_assign_stmt)
    my_assignment = my_assign_res.scalars().first()

    # Department isolation: Expert must belong to the department of this question unless assigned
    if not my_assignment and question.primary_department_id and not has_department_access(current_user, question.primary_department_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="በዚህ ዘርፍ ውስጥ ለሚገኝ ጥያቄ መልስ የመስጠት ፈቃድ የለዎትም",
        )

    # Assignment isolation: If question is assigned to another expert, block access
    other_assign_stmt = select(Assignment).where(
        Assignment.question_id == ans_in.question_id,
        Assignment.expert_id != expert_id,
        Assignment.assignment_status.in_(["ACCEPTED", "PENDING", "COMPLETED"]),
    )
    other_assign_res = await db.execute(other_assign_stmt)
    if other_assign_res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ይህ ጥያቄ ለሌላ ባለሙያ ተመድቧል፤ መልስ ለመስጠት ፈቃድ የለዎትም",
        )

    now = datetime.now(timezone.utc)

    # Check if draft exists
    ans_stmt = (
        select(Answer)
        .where(Answer.question_id == ans_in.question_id, Answer.expert_id == expert_id)
        .order_by(desc(Answer.created_at))
    )
    ans_res = await db.execute(ans_stmt)
    answer = ans_res.scalars().first()

    is_sensitive = (
        question.confidentiality_level in ["SENSITIVE", "HIGHLY_CONFIDENTIAL", "RESTRICTED"]
        or question.urgency_level in ["EMERGENCY", "CRITICAL"]
    )

    if not answer:
        answer = Answer(
            question_id=ans_in.question_id,
            expert_id=expert_id,
            answer_text=ans_in.answer_text,
            answer_status="DRAFT",
        )
        db.add(answer)
        await db.flush()
    else:
        answer.answer_text = ans_in.answer_text

    # Collect values needed for the Celery dispatch *before* committing so they
    # survive the session expiry that follows db.commit().  The task itself is
    # only queued *after* the commit so the worker never races against an
    # uncommitted row.
    _celery_dispatch: Optional[dict] = None

    if ans_in.submit_for_review:
        answer.submitted_at = now
        if is_sensitive:
            answer.answer_status = "SUBMITTED_FOR_REVIEW"
            question.status = "ANSWER_REVIEW"
        else:
            # Routine question: auto-approved without a separate review step.
            # NOTE: approval ≠ delivery. sent_at is set only after confirmed Telegram delivery.
            answer.answer_status = "APPROVED"
            question.status = "COMPLETED"

            # Create notification for question sender
            notif = Notification(
                recipient_id=question.sender_id,
                question_id=question.id,
                notification_type="ANSWER_READY",
                message=f"ለጥያቄዎ ({question.ticket_number}) ምላሽ ተዘጋጅቷል!",
            )
            db.add(notif)

            # Capture values for the Celery task while still inside the session.
            # The task is dispatched only after db.commit() completes successfully.
            if question.sender and question.sender.telegram_user_id:
                sender_lang = getattr(question.sender, "language", None) or "am"
                if sender_lang == "en":
                    telegram_msg = (
                        f"<b>Ethiopian Orthodox Tewahedo Church — Expert Platform</b>\n\n"
                        f"Your question (Ticket: <code>{question.ticket_number}</code>) has been answered by an expert:\n\n"
                        f"<b>Answer:</b>\n{answer.answer_text}\n\n"
                        f"<i>You can view your answer anytime in the bot using 'View Answer'.</i>"
                    )
                elif sender_lang == "om":
                    telegram_msg = (
                        f"<b>Waldaa Ortodoksii Tawaahidoo Itoophiyaa — Waltajjii Ogeessotaa</b>\n\n"
                        f"Gaaffii keessaniif (Lakkoofsa Tikeetii: <code>{question.ticket_number}</code>) deebiin ogeessaa kennameera:\n\n"
                        f"<b>Deebii:</b>\n{answer.answer_text}\n\n"
                        f"<i>Gara fuulduraattis 'Deebii Koo Ilaali' cuqaasuun deebii keessan ilaaluu dandeessu.</i>"
                    )
                else:
                    telegram_msg = (
                        f"<b>የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን — የሊቃውንትና ባለሙያዎች መድረክ</b>\n\n"
                        f"ለጥያቄዎ (ቲኬት፦ <code>{question.ticket_number}</code>) የሊቃውንት ምላሽ ቀርቧል፦\n\n"
                        f"<b>ምላሽ፦</b>\n{answer.answer_text}\n\n"
                        f"<i>በማናቸውም ጊዜ በቦቱ ላይ 'የተሰጠኝን መልስ ማየት' የሚለውን በመምረጥ መመልከት ይችላሉ።</i>"
                    )
                _celery_dispatch = {
                    "chat_id": str(question.sender.telegram_user_id),
                    "message": telegram_msg,
                    "answer_id": answer.id,
                    "ticket_number": question.ticket_number,
                }

    audit = AuditLog(
        actor_id=current_user.id,
        action="ANSWER_UPDATED" if not ans_in.submit_for_review else "ANSWER_SUBMITTED",
        entity_type="Answer",
        entity_id=answer.id,
        new_values={"status": answer.answer_status, "question_status": question.status},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(answer)

    # Dispatch the Celery task only after the transaction is durably committed.
    # If dispatch fails the answer row is already APPROVED/PENDING in the database,
    # so an admin can still trigger delivery manually via POST /answers/{id}/deliver.
    if _celery_dispatch:
        try:
            from app.worker import send_telegram_notification
            send_telegram_notification.delay(
                chat_id=_celery_dispatch["chat_id"],
                message=_celery_dispatch["message"],
                answer_id=_celery_dispatch["answer_id"],
            )
            logger.info(
                "Celery Telegram delivery task dispatched for answer_id=%s ticket=%s",
                _celery_dispatch["answer_id"],
                _celery_dispatch["ticket_number"],
            )
        except Exception as exc:
            logger.warning(
                "Could not dispatch Celery Telegram notification for answer_id=%s: %s — "
                "answer is committed (APPROVED/PENDING); use POST /answers/%s/deliver to retry.",
                _celery_dispatch["answer_id"],
                exc,
                _celery_dispatch["answer_id"],
            )

    return AnswerResponse(
        id=answer.id,
        question_id=answer.question_id,
        expert_id=answer.expert_id,
        expert_name=current_user.full_name,
        answer_text=answer.answer_text,
        answer_status=answer.answer_status,
        submitted_at=answer.submitted_at,
        sent_at=answer.sent_at,
        delivery_status=getattr(answer, "delivery_status", None) or "PENDING",
        created_at=answer.created_at,
    )


@router.get("/question/{question_id}", response_model=List[AnswerResponse])
async def get_answers_for_question(
    question_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    q_stmt = select(Question).where(Question.id == question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    # Enforce strict authorization: SUPER_ADMIN, matching DEPARTMENT_HEAD, or assigned EXPERT
    authorized = False
    if is_super_admin(current_user):
        authorized = True
    elif (
        is_department_head(current_user)
        and question.primary_department_id in get_department_head_dept_ids(current_user)
    ):
        authorized = True
    elif current_user.expert_profile:
        a_check = await db.execute(
            select(Assignment.id).where(
                Assignment.question_id == question_id,
                Assignment.expert_id == current_user.expert_profile.id,
            )
        )
        if a_check.scalars().first():
            authorized = True

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="የዚህን ጥያቄ መልስና የባለሙያ መረጃ የማየት ፈቃድ የለዎትም",
        )

    stmt = (
        select(Answer)
        .where(Answer.question_id == question_id)
        .options(selectinload(Answer.expert).selectinload(ExpertProfile.user))
        .order_by(desc(Answer.created_at))
    )
    result = await db.execute(stmt)
    answers = result.scalars().all()

    resp = []
    for a in answers:
        resp.append(
            AnswerResponse(
                id=a.id,
                question_id=a.question_id,
                expert_id=a.expert_id,
                expert_name=a.expert.user.full_name if a.expert and a.expert.user else None,
                answer_text=a.answer_text,
                answer_status=a.answer_status,
                submitted_at=a.submitted_at,
                sent_at=a.sent_at,
                delivery_status=getattr(a, "delivery_status", None) or "PENDING",
                created_at=a.created_at,
            )
        )
    return resp


async def _send_telegram_api(url: str, payload: dict) -> httpx.Response:
    """Internal helper to dispatch Telegram HTTP requests, isolated for test mocking."""
    async with httpx.AsyncClient(timeout=10.0) as http_client:
        return await http_client.post(url, json=payload)


@router.post("/{answer_id}/deliver", response_model=AnswerDeliveryResponse)
async def deliver_answer_to_sender(
    answer_id: str,
    req: AnswerDeliveryRequest = AnswerDeliveryRequest(),
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger private Telegram delivery of an approved answer to the question sender.
    Only approved answers may be delivered. Tracks delivery status in notifications table.
    Delivery must be confirmed successful by Telegram before setting answer.sent_at.
    Failed deliveries remain eligible for retry.
    """
    from app.worker import mask_chat_id

    # Force redelivery requires explicit SUPER_ADMIN or SUB_ADMIN authority —
    # DEPARTMENT_HEAD alone cannot initiate manual reconciliation delivery.
    if req.force_redeliver:
        requester_roles = {ur.role.role_name for ur in current_user.roles if ur.role}
        if not requester_roles.intersection({"SUPER_ADMIN", "SUB_ADMIN"}):
            raise HTTPException(
                status_code=403,
                detail="የግዳጅ ዳግም ማድረስ (Force Redeliver) የተፈቀደው ለ SUPER_ADMIN ወይም SUB_ADMIN ብቻ ነው፤ "
                       "UNCERTAIN ሁኔታ ካረጋገጡ በኋላ ብቻ ይጠቀሙበት።"
            )

    stmt = (
        select(Answer)
        .where(Answer.id == answer_id)
        .options(selectinload(Answer.question).selectinload(Question.sender))
    )
    result = await db.execute(stmt)
    answer = result.scalars().first()
    if not answer:
        raise HTTPException(status_code=404, detail="የመልስ ረቂቁ አልተገኘም")

    if answer.answer_status != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail=f"ምላሽ ሊደርስ አይችልም — ሁኔታ፦ {answer.answer_status}. ፈቅደው ያስገቡ።"
        )

    question = answer.question
    if not question or not has_department_access(current_user, question.primary_department_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="በዚህ ዘርፍ መልስ የማድረስ ፈቃድ የለዎትም",
        )
    sender = question.sender if question else None

    if not sender or not sender.telegram_user_id:
        # No Telegram ID — mark notification but cannot deliver via bot
        notif = Notification(
            recipient_id=question.sender_id,
            question_id=question.id,
            notification_type="ANSWER_DELIVERY_SKIPPED",
            message=f"ምላሽ ({question.ticket_number}) ለቴሌግራም ማድረስ አልተቻለም — ቴሌግራም ID ያልተቀመጠ።",
            delivery_status="FAILED",
        )
        db.add(notif)
        await db.commit()
        return AnswerDeliveryResponse(
            answer_id=answer_id,
            question_id=answer.question_id,
            delivery_status="SKIPPED_NO_TELEGRAM",
            message="ተጠቃሚው ቴሌግራም ID ያልተቀመጠ — ምላሽ ለቴሌግራም ሊደርስ አይችልም",
        )

    # Acquire atomic delivery claim via dedicated delivery service
    from app.services.delivery_service import acquire_delivery_claim, finalize_delivery

    claimed, claim_token, status_code, answer = await acquire_delivery_claim(
        db,
        answer_id=answer_id,
        force_redeliver=req.force_redeliver,
    )

    if not claimed:
        if status_code == "SKIPPED_ALREADY_SENT":
            return AnswerDeliveryResponse(
                answer_id=answer_id,
                question_id=answer.question_id,
                delivery_status="SKIPPED_ALREADY_SENT",
                message="ምላሹ ቀደም ሲል ተልኳል",
            )
        elif status_code == "IN_PROGRESS":
            return AnswerDeliveryResponse(
                answer_id=answer_id,
                question_id=answer.question_id,
                delivery_status="IN_PROGRESS",
                message="ምላሹ በአሁኑ ሰዓት በመላክ ላይ ነው። እባክዎ ጥቂት ሰከንዶች ይጠብቁ።",
            )
        elif status_code == "UNCERTAIN":
            return AnswerDeliveryResponse(
                answer_id=answer_id,
                question_id=answer.question_id,
                delivery_status="UNCERTAIN",
                message="የቴሌግራም መልስ ማድረስ ሁኔታ ያልተረጋገጠ ነው (Timeout/Uncertain)። የተደጋገመ መልዕክት እንዳይላክ እባክዎ በእጅ ያረጋግጡ ወይም በአስተዳዳሪ force_redeliver ይጠቀሙ።",
            )
        elif status_code == "NOT_FOUND":
            raise HTTPException(status_code=404, detail="የመልስ ረቂቁ አልተገኘም")
        elif status_code == "NOT_APPROVED":
            raise HTTPException(status_code=400, detail="ምላሽ ሊደርስ አይችልም — ፈቅደው ያስገቡ።")
        else:
            return AnswerDeliveryResponse(
                answer_id=answer_id,
                question_id=answer.question_id,
                delivery_status=status_code,
                message="ማድረስ አልተቻለም",
            )

    # Format localized Telegram message
    sender_lang = getattr(sender, "language", None) or "am"
    if sender_lang == "en":
        telegram_msg = (
            f"<b>Ethiopian Orthodox Tewahedo Church — Expert Platform</b>\n\n"
            f"An approved expert answer is ready for your question (Ticket: <code>{question.ticket_number}</code>):\n\n"
            f"<b>Answer:</b>\n{answer.answer_text}\n\n"
            f"<i>You can view your answer anytime in the bot using 'View Answer'.</i>"
        )
    elif sender_lang == "om":
        telegram_msg = (
            f"<b>Waldaa Ortodoksii Tawaahidoo Itoophiyaa — Waltajjii Ogeessotaa</b>\n\n"
            f"Gaaffii keessaniif (Lakkoofsa Tikeetii: <code>{question.ticket_number}</code>) deebiin ogeessaa kennameera:\n\n"
            f"<b>Deebii:</b>\n{answer.answer_text}\n\n"
            f"<i>Gara fuulduraattis 'Deebii Koo Ilaali' cuqaasuun deebii keessan ilaaluu dandeessu.</i>"
        )
    else:
        telegram_msg = (
            f"<b>የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን — የሊቃውንትና ባለሙያዎች መድረክ</b>\n\n"
            f"ለጥያቄዎ (ቲኬት፦ <code>{question.ticket_number}</code>) የተሰጠው የሊቃውንት ምላሽ ቀርቧል፦\n\n"
            f"<b>ምላሽ፦</b>\n{answer.answer_text}\n\n"
            f"<i>በማናቸውም ጊዜ በቦቱ ላይ 'የተሰጠኝን መልስ ማየት' የሚለውን በመምረጥ መመልከት ይችላሉ።</i>"
        )

    # Attempt delivery to Telegram with outcome classification
    from app.core.config import settings
    bot_token = settings.TELEGRAM_BOT_TOKEN
    delivery_outcome = "FAILED"
    delivery_error: Optional[str] = None

    if not bot_token or "placeholder" in bot_token:
        delivery_outcome = "FAILED"
        delivery_error = "Placeholder or unconfigured Telegram bot token"
    else:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": str(sender.telegram_user_id),
            "text": telegram_msg,
            "parse_mode": "HTML",
        }
        try:
            resp = await _send_telegram_api(url, payload)
            if resp.status_code == 200:
                delivery_outcome = "DELIVERED"
            elif resp.status_code in [400, 401, 403, 404]:
                delivery_outcome = "FAILED"
                delivery_error = f"Telegram rejected with HTTP {resp.status_code}: {resp.text}"
                logger.warning(
                    "Telegram delivery confirmed rejected for chat_id=%s with status %s",
                    mask_chat_id(sender.telegram_user_id),
                    resp.status_code,
                )
            elif resp.status_code == 504:
                delivery_outcome = "UNCERTAIN"
                delivery_error = "Telegram HTTP 504 Gateway Timeout: Outcome uncertain"
                logger.warning(
                    "Telegram HTTP 504 timeout for chat_id=%s",
                    mask_chat_id(sender.telegram_user_id),
                )
            else:
                delivery_outcome = "FAILED"
                delivery_error = f"Telegram API returned status {resp.status_code}"
                logger.warning(
                    "Telegram delivery failed for chat_id=%s with status %s",
                    mask_chat_id(sender.telegram_user_id),
                    resp.status_code,
                )
        except (httpx.TimeoutException, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout) as exc:
            delivery_outcome = "UNCERTAIN"
            delivery_error = f"Telegram dispatch timed out ({type(exc).__name__}): Outcome uncertain"
            logger.warning(
                "Telegram timeout for chat_id=%s: %s",
                mask_chat_id(sender.telegram_user_id),
                exc,
            )
        except (httpx.ConnectError, httpx.UnsupportedProtocol) as exc:
            delivery_outcome = "FAILED"
            delivery_error = f"Telegram connection failed: {exc}"
            logger.warning(
                "Telegram connection failed for chat_id=%s: %s",
                mask_chat_id(sender.telegram_user_id),
                exc,
            )
        except Exception as exc:
            delivery_outcome = "UNCERTAIN"
            delivery_error = f"Ambiguous Telegram network error during dispatch: {exc}"
            logger.warning(
                "Ambiguous Telegram dispatch error for chat_id=%s: %s",
                mask_chat_id(sender.telegram_user_id),
                exc,
            )

    finish_now = datetime.now(timezone.utc)

    fin_ok, fin_status = await finalize_delivery(
        db,
        answer_id=answer_id,
        claim_token=claim_token,
        outcome=delivery_outcome,
        error_detail=delivery_error,
    )

    if not fin_ok and fin_status == "SUPERSEDED":
        logger.error("Claim token superseded for answer_id=%s during delivery!", answer_id)
        return AnswerDeliveryResponse(
            answer_id=answer_id,
            question_id=answer.question_id,
            delivery_status="SUPERSEDED",
            message="የይገባኛል መለያ (Claim Token) ተቀይሯል፤ የውጤት መደጋገም ተከልክሏል።",
        )

    if delivery_outcome == "DELIVERED":
        notif = Notification(
            recipient_id=question.sender_id,
            question_id=question.id,
            notification_type="ANSWER_READY",
            message=f"ለጥያቄዎ ({question.ticket_number}) ምላሽ ተዘጋጅቷል! በቴሌግራም ቦቱ ላይ ይመልከቱ።",
            delivery_status="DELIVERED",
            sent_at=finish_now,
        )
        db.add(notif)
        audit = AuditLog(
            actor_id=current_user.id,
            action="ANSWER_DELIVERED",
            entity_type="Answer",
            entity_id=answer.id,
            new_values={
                "question_id": question.id,
                "ticket_number": question.ticket_number,
                "delivery_channel": "TELEGRAM",
                "sent_at": finish_now.isoformat(),
                "force_redeliver": req.force_redeliver,
                "reconciled_from": "MANUAL_RECONCILIATION" if req.force_redeliver else None,
            },
        )
        db.add(audit)
        await db.commit()

        logger.info(
            "Answer delivery confirmed: answer_id=%s ticket=%s chat_id=%s",
            answer_id,
            question.ticket_number,
            mask_chat_id(sender.telegram_user_id),
        )

        return AnswerDeliveryResponse(
            answer_id=answer_id,
            question_id=answer.question_id,
            delivery_status="DELIVERED",
            message=f"ምላሽ ለጥያቄ ({question.ticket_number}) በተሳካ ሁኔታ ደርሷል",
        )

    elif delivery_outcome == "UNCERTAIN":
        notif = Notification(
            recipient_id=question.sender_id,
            question_id=question.id,
            notification_type="ANSWER_READY",
            message=f"ለጥያቄዎ ({question.ticket_number}) የተዘጋጀው ምላሽ ማድረስ አልተረጋገጠም (Uncertain)።",
            delivery_status="UNCERTAIN",
        )
        db.add(notif)
        audit = AuditLog(
            actor_id=current_user.id,
            action="ANSWER_DELIVERY_UNCERTAIN",
            entity_type="Answer",
            entity_id=answer.id,
            new_values={
                "question_id": question.id,
                "ticket_number": question.ticket_number,
                "error": delivery_error,
                "force_redeliver": req.force_redeliver,
            },
        )
        db.add(audit)
        await db.commit()

        logger.warning(
            "Answer delivery outcome uncertain: answer_id=%s ticket=%s chat_id=%s error=%s",
            answer_id,
            question.ticket_number,
            mask_chat_id(sender.telegram_user_id),
            delivery_error,
        )

        return AnswerDeliveryResponse(
            answer_id=answer_id,
            question_id=answer.question_id,
            delivery_status="UNCERTAIN",
            message=f"የቴሌግራም መልስ ማድረስ ሁኔታ አልተረጋገጠም (Uncertain)፦ {delivery_error}። እባክዎ በእጅ ያረጋግጡ።",
        )

    else:
        # Confirmed FAILED: DO NOT set sent_at! Remains eligible for safe retry.
        notif = Notification(
            recipient_id=question.sender_id,
            question_id=question.id,
            notification_type="ANSWER_READY",
            message=f"ለጥያቄዎ ({question.ticket_number}) የተዘጋጀው ምላሽ በቴሌግራም ማድረስ አልተሳካም።",
            delivery_status="FAILED",
        )
        db.add(notif)
        audit = AuditLog(
            actor_id=current_user.id,
            action="ANSWER_DELIVERY_FAILED",
            entity_type="Answer",
            entity_id=answer.id,
            new_values={
                "question_id": question.id,
                "ticket_number": question.ticket_number,
                "error": delivery_error,
                "force_redeliver": req.force_redeliver,
            },
        )
        db.add(audit)
        await db.commit()

        logger.warning(
            "Answer delivery failed: answer_id=%s ticket=%s chat_id=%s error=%s",
            answer_id,
            question.ticket_number,
            mask_chat_id(sender.telegram_user_id),
            delivery_error,
        )

        return AnswerDeliveryResponse(
            answer_id=answer_id,
            question_id=answer.question_id,
            delivery_status="FAILED",
            message=f"ምላሹን ለቴሌግራም ማድረስ አልተቻለም፦ {delivery_error}",
        )

