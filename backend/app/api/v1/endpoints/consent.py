"""
Consent endpoint — genuine Telegram sender consent for publication.

Security model:
- All writes use X-Bot-Service-Secret (bot-to-backend shared secret).
- X-Telegram-User-Id header identifies the sender; the backend verifies they own the question.
- Consent decisions are written to consent_records with an audit log entry.
- Withdrawal is a NEW append-only record (previous grant preserved); withdrawal blocks publication.
- Administrators CANNOT call this endpoint; it is exclusively for the bot service.
- Telegram IDs are never returned to dashboard endpoints.

CONSENT_TEXT_VERSION must be bumped whenever the wording presented to the user changes.
"""
import secrets
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.models import ConsentRecord, Question, User, AuditLog
from app.schemas.schemas import (
    TelegramConsentRequest,
    TelegramConsentWithdrawRequest,
    ConsentStatusResponse,
)
from app.core.config import settings

router = APIRouter()

# Consent text version — bump this string whenever the consent wording changes.
CONSENT_TEXT_VERSION = "v1.0-2026-11"
CONSENT_TEXT_AM = (
    "ጥያቄዬ እና ተሰጠኝ የሚለው ምላሽ፣ ስሜ እና የግል መረጃዬ ሳይጠቀሱ፣ "
    "ሙሉ በሙሉ ስምን አስቀርቶ፣ ለሕዝብ ቴሌግራም ቻናላችን ሊታተም ፈቃዴን እሰጣለሁ።"
)
CONSENT_TEXT_EN = (
    "I consent for my question and expert answer to be published anonymously "
    "on the public Telegram channel, with no personal identifiers disclosed."
)


# ---------------------------------------------------------------------------
# Internal helper — verify bot service secret only (not admin JWT)
# ---------------------------------------------------------------------------
def _require_bot_secret(
    x_bot_service_secret: Optional[str] = Header(None, alias="X-Bot-Service-Secret"),
) -> None:
    expected = getattr(settings, "BOT_SERVICE_SECRET", None)
    if (
        not expected
        or not x_bot_service_secret
        or not secrets.compare_digest(x_bot_service_secret.strip(), expected.strip())
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bot service credentials",
        )


# ---------------------------------------------------------------------------
# POST /consent/telegram  — record grant or decline
# ---------------------------------------------------------------------------
@router.post("/telegram", status_code=status.HTTP_201_CREATED)
async def record_telegram_consent(
    body: TelegramConsentRequest,
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    _: None = Depends(_require_bot_secret),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Bot-only: record explicit sender consent or decline for a specific question.

    - Verifies the question exists and belongs to the calling Telegram user.
    - Writes an append-only ConsentRecord row (grants AND declines both logged).
    - Records an AuditLog entry.
    - Returns a summary without exposing the sender's Telegram ID or full name.
    """
    if not x_telegram_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Telegram-User-Id header is required",
        )

    telegram_id_str = str(x_telegram_user_id).strip()

    # Resolve the sender user record by Telegram ID
    user_stmt = select(User).where(User.telegram_user_id == telegram_id_str)
    user_res = await db.execute(user_stmt)
    sender = user_res.scalars().first()
    if not sender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ተጠቃሚ አልተገኘም",
        )

    # Resolve the question and verify ownership
    q_stmt = select(Question).where(Question.id == body.question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ጥያቄው አልተገኘም",
        )

    if question.sender_id != sender.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ይህ ጥያቄ ለዚህ ተጠቃሚ አይደለም",
        )

    # Check whether we already have a valid grant to prevent duplicates
    # (append is still allowed so the audit trail is preserved — but we detect no-ops)
    latest_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == sender.id,
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    latest_res = await db.execute(latest_stmt)
    latest = latest_res.scalars().first()

    # Idempotency: if the most recent record has the same decision, do not duplicate
    if latest and latest.consent_given == body.consent_given:
        return {
            "question_id": body.question_id,
            "consent_given": body.consent_given,
            "idempotent": True,
            "message": (
                "ቀደም ሲሎ ተመሳሳይ ፈቃድ ተሰጥቷል።"
                if body.consent_given
                else "ቀደም ሲሎ ተቃውሞ ቀርቧል።"
            ),
        }

    # Write append-only consent record
    consent_text = (
        (CONSENT_TEXT_AM if body.language == "am" else CONSENT_TEXT_EN)
        + f" [{CONSENT_TEXT_VERSION}]"
    )
    record = ConsentRecord(
        user_id=sender.id,
        question_id=question.id,
        consent_type="PUBLICATION",
        consent_given=body.consent_given,
        consent_text=consent_text,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(record)

    action = "SENDER_CONSENT_GRANTED" if body.consent_given else "SENDER_CONSENT_DECLINED"
    audit = AuditLog(
        actor_id=sender.id,
        action=action,
        entity_type="ConsentRecord",
        entity_id=record.id,
        new_values={
            "question_id": question.id,
            "consent_type": "PUBLICATION",
            "consent_given": body.consent_given,
            "consent_text_version": CONSENT_TEXT_VERSION,
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(record)

    return {
        "question_id": body.question_id,
        "consent_given": body.consent_given,
        "consent_record_id": record.id,
        "recorded_at": record.recorded_at.isoformat(),
        "idempotent": False,
    }


# ---------------------------------------------------------------------------
# POST /consent/telegram/withdraw  — record withdrawal
# ---------------------------------------------------------------------------
@router.post("/telegram/withdraw", status_code=status.HTTP_200_OK)
async def withdraw_telegram_consent(
    body: TelegramConsentWithdrawRequest,
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    _: None = Depends(_require_bot_secret),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Bot-only: withdraw a previously granted publication consent.

    - Appends a new ConsentRecord with consent_given=False (prior grants preserved).
    - Records an AuditLog entry.
    - Caller must pass the question_id; ownership is verified.
    """
    if not x_telegram_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Telegram-User-Id header is required",
        )

    telegram_id_str = str(x_telegram_user_id).strip()

    user_stmt = select(User).where(User.telegram_user_id == telegram_id_str)
    user_res = await db.execute(user_stmt)
    sender = user_res.scalars().first()
    if not sender:
        raise HTTPException(status_code=404, detail="ተጠቃሚ አልተገኘም")

    q_stmt = select(Question).where(Question.id == body.question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    if question.sender_id != sender.id:
        raise HTTPException(status_code=403, detail="ይህ ጥያቄ ለዚህ ተጠቃሚ አይደለም")

    # Confirm there is at least one prior grant to withdraw
    grant_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == sender.id,
            ConsentRecord.question_id == question.id,
            ConsentRecord.consent_type == "PUBLICATION",
            ConsentRecord.consent_given == True,
        )
        .limit(1)
    )
    grant_res = await db.execute(grant_stmt)
    prior_grant = grant_res.scalars().first()
    if not prior_grant:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="ቀደም ሲሎ ፈቃድ አልተሰጠም። ለማቋረጥ አስቀድሞ ፈቃድ መሰጠት አለበት።",
        )

    # Append withdrawal record
    record = ConsentRecord(
        user_id=sender.id,
        question_id=question.id,
        consent_type="PUBLICATION",
        consent_given=False,
        consent_text=f"WITHDRAWN by sender. Reason: {body.reason or 'Not specified'} [{CONSENT_TEXT_VERSION}]",
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(record)

    audit = AuditLog(
        actor_id=sender.id,
        action="SENDER_CONSENT_WITHDRAWN",
        entity_type="ConsentRecord",
        entity_id=record.id,
        new_values={
            "question_id": question.id,
            "consent_type": "PUBLICATION",
            "consent_given": False,
            "reason": body.reason or "Not specified",
            "consent_text_version": CONSENT_TEXT_VERSION,
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(record)

    return {
        "question_id": body.question_id,
        "withdrawn": True,
        "consent_record_id": record.id,
        "recorded_at": record.recorded_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# GET /consent/telegram/status/{question_id}  — check current consent status
# ---------------------------------------------------------------------------
@router.get("/telegram/status/{question_id}", response_model=ConsentStatusResponse)
async def get_consent_status(
    question_id: str,
    x_telegram_user_id: Optional[str] = Header(None, alias="X-Telegram-User-Id"),
    _: None = Depends(_require_bot_secret),
    db: AsyncSession = Depends(get_db),
) -> ConsentStatusResponse:
    """
    Bot-only: returns the effective (latest) consent status for a question-sender pair.
    Does NOT expose the sender's Telegram ID or personal details.
    """
    if not x_telegram_user_id:
        raise HTTPException(status_code=400, detail="X-Telegram-User-Id header is required")

    telegram_id_str = str(x_telegram_user_id).strip()

    user_stmt = select(User).where(User.telegram_user_id == telegram_id_str)
    user_res = await db.execute(user_stmt)
    sender = user_res.scalars().first()
    if not sender:
        raise HTTPException(status_code=404, detail="ተጠቃሚ አልተገኘም")

    q_stmt = select(Question).where(Question.id == question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    if question.sender_id != sender.id:
        raise HTTPException(status_code=403, detail="ይህ ጥያቄ ለዚህ ተጠቃሚ አይደለም")

    latest_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == sender.id,
            ConsentRecord.question_id == question_id,
            ConsentRecord.consent_type == "PUBLICATION",
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    latest_res = await db.execute(latest_stmt)
    latest = latest_res.scalars().first()

    return ConsentStatusResponse(
        question_id=question_id,
        has_consent=latest.consent_given if latest else False,
        has_any_record=latest is not None,
        recorded_at=latest.recorded_at if latest else None,
    )
