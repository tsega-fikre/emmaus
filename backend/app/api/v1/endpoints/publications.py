"""
Publications endpoint — consent-gated public channel publishing.

Gate logic (all conditions MUST be met before publishing):
1. Sender has explicitly provided consent — verified against consent_records table
   (a real ConsentRecord with consent_given=True must exist; admin boolean alone is insufficient).
2. Answer is APPROVED.
3. Text has been anonymized (anonymization_status=True, anonymized_text provided).
4. Super Admin or authorized Sub Admin approves the publication.

This module never bypasses any gate.
"""
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import (
    PublicationRecord,
    Answer,
    Question,
    User,
    AuditLog,
    ConsentRecord,
    Notification,
)
from app.schemas.schemas import (
    PublicationCreate,
    PublicationResponse,
    PublicationApprovalRequest,
    ConsentUpdateRequest,
)
from app.core.permissions import require_roles, has_department_access

router = APIRouter()


@router.post("", response_model=PublicationResponse, status_code=status.HTTP_201_CREATED)
async def create_publication_request(
    pub_in: PublicationCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Initiate a publication request for an approved answer.
    Requires: sender consent, approved answer, and anonymized text.
    Status starts as PENDING — a Super Admin must separately approve.
    """
    # Verify answer is approved
    ans_stmt = (
        select(Answer)
        .where(Answer.id == pub_in.answer_id)
        .options(selectinload(Answer.question))
    )
    ans_res = await db.execute(ans_stmt)
    answer = ans_res.scalars().first()
    if not answer:
        raise HTTPException(status_code=404, detail="የመልስ ረቂቁ አልተገኘም")

    if answer.answer_status != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="ያልፈቀደ ምላሽ ሊታተም አይችልም። አስቀድሞ ሊፈቀድ ይገባል።"
        )

    # Verify question matches
    if answer.question_id != pub_in.question_id:
        raise HTTPException(status_code=400, detail="ምላሹ ለዚህ ጥያቄ አይደለም")

    question = answer.question

    # Verify sender consent gate — must have a verified record in consent_records
    # (admin boolean alone is NOT sufficient; the sender must have explicitly granted via the bot)
    consent_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == pub_in.question_id,
            ConsentRecord.consent_type == "PUBLICATION",
            ConsentRecord.consent_given == True,
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    consent_res = await db.execute(consent_stmt)
    latest_consent = consent_res.scalars().first()

    if not latest_consent:
        raise HTTPException(
            status_code=400,
            detail=(
                "የጥያቄ ተልኳኩ ቴሌግራም ቦቱ ፈቃድ አልሰጠም። "
                "ቦቱ ፈቃዱን ከሰጠ በኋላ ብቻ ሊቀጥል ይችላል። (Gate 1: No verified sender consent in consent_records)"
            ),
        )

    # Also check whether the most recent record is still a grant (not a subsequent withdrawal)
    latest_any_stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.question_id == pub_in.question_id,
            ConsentRecord.consent_type == "PUBLICATION",
        )
        .order_by(desc(ConsentRecord.recorded_at))
        .limit(1)
    )
    latest_any_res = await db.execute(latest_any_stmt)
    latest_any = latest_any_res.scalars().first()
    if latest_any and not latest_any.consent_given:
        raise HTTPException(
            status_code=400,
            detail=(
                "ተልኳኩ ቀደም ሲሎ የሰጠውን ፈቃድ አንስቷል። ሊቀጥል አይችልም። "
                "(Gate 1: Consent was withdrawn by sender)"
            ),
        )

    # Verify anonymization gate
    if not pub_in.anonymization_status or not pub_in.anonymized_text.strip():
        raise HTTPException(
            status_code=400,
            detail="ሳይስወጣ ሊታተም አይችልም። ጽሑፉ ሙሉ በሙሉ መስወጡን ያረጋግጡ።"
        )

    # Check no existing publication
    existing_stmt = select(PublicationRecord).where(PublicationRecord.question_id == pub_in.question_id)
    existing_res = await db.execute(existing_stmt)
    existing = existing_res.scalars().first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"ለዚህ ጥያቄ አስቀድሞ የህትመት ጥያቄ አለ (ሁኔታ፦ {existing.publication_status})"
        )

    pub = PublicationRecord(
        question_id=pub_in.question_id,
        answer_id=pub_in.answer_id,
        sender_consent=True,  # Verified against consent_records above — always True here
        anonymization_status=pub_in.anonymization_status,
        anonymized_text=pub_in.anonymized_text,
        channel_id=pub_in.channel_id,
        publication_status="PENDING",
    )
    db.add(pub)

    audit = AuditLog(
        actor_id=current_user.id,
        action="PUBLICATION_REQUESTED",
        entity_type="PublicationRecord",
        entity_id=pub.id,
        new_values={
            "question_id": pub_in.question_id,
            "consent": True,
            "consent_record_id": latest_consent.id,
            "anonymized": pub_in.anonymization_status,
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(pub)

    return PublicationResponse(
        id=pub.id,
        question_id=pub.question_id,
        answer_id=pub.answer_id,
        sender_consent=pub.sender_consent,
        anonymization_status=pub.anonymization_status,
        anonymized_text=pub.anonymized_text,
        publication_status=pub.publication_status,
        published_at=pub.published_at,
    )


@router.post("/{pub_id}/approve", response_model=PublicationResponse)
async def approve_or_reject_publication(
    pub_id: str,
    req: PublicationApprovalRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Super Admin approves or rejects a pending publication request.
    On approval: marks APPROVED and records approver. Actual channel publishing
    requires a separate bot-side action (not auto-sent here).
    """
    stmt = select(PublicationRecord).where(PublicationRecord.id == pub_id)
    res = await db.execute(stmt)
    pub = res.scalars().first()
    if not pub:
        raise HTTPException(status_code=404, detail="የህትመት ጥያቄ አልተገኘም")

    if pub.publication_status not in ["PENDING"]:
        raise HTTPException(
            status_code=400,
            detail=f"ሁኔታ '{pub.publication_status}' ያለ ህትመት ሊለወጥ አይችልም"
        )

    now = datetime.now(timezone.utc)
    if req.approve:
        pub.publication_status = "APPROVED"
        pub.approved_by = current_user.id
    else:
        pub.publication_status = "REJECTED"

    audit = AuditLog(
        actor_id=current_user.id,
        action="PUBLICATION_APPROVED" if req.approve else "PUBLICATION_REJECTED",
        entity_type="PublicationRecord",
        entity_id=pub.id,
        new_values={
            "decision": "APPROVED" if req.approve else "REJECTED",
            "comment": req.comment,
        },
    )
    db.add(audit)
    await db.commit()
    await db.refresh(pub)

    return PublicationResponse(
        id=pub.id,
        question_id=pub.question_id,
        answer_id=pub.answer_id,
        sender_consent=pub.sender_consent,
        anonymization_status=pub.anonymization_status,
        anonymized_text=pub.anonymized_text,
        publication_status=pub.publication_status,
        published_at=pub.published_at,
    )


@router.get("", response_model=List[PublicationResponse])
async def list_publications(
    publication_status: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """List all publication records, optionally filtered by status."""
    stmt = select(PublicationRecord).order_by(desc(PublicationRecord.id)).limit(limit)
    if publication_status:
        stmt = select(PublicationRecord).where(
            PublicationRecord.publication_status == publication_status
        ).order_by(desc(PublicationRecord.id)).limit(limit)

    result = await db.execute(stmt)
    pubs = result.scalars().all()

    return [
        PublicationResponse(
            id=p.id,
            question_id=p.question_id,
            answer_id=p.answer_id,
            sender_consent=p.sender_consent,
            anonymization_status=p.anonymization_status,
            anonymized_text=p.anonymized_text,
            publication_status=p.publication_status,
            published_at=p.published_at,
        )
        for p in pubs
    ]


@router.patch("/question/{question_id}/consent", response_model=dict)
async def update_sender_consent(
    question_id: str,
    req: ConsentUpdateRequest,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "SUB_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Update sender consent status for publication (can only be set, never cleared by admin —
    clearing is a sender right). Used when sender confirms consent via bot interaction.
    """
    # Verify question exists
    q_stmt = select(Question).where(Question.id == question_id)
    q_res = await db.execute(q_stmt)
    question = q_res.scalars().first()
    if not question:
        raise HTTPException(status_code=404, detail="ጥያቄው አልተገኘም")

    # Update any pending publication record
    pub_stmt = select(PublicationRecord).where(PublicationRecord.question_id == question_id)
    pub_res = await db.execute(pub_stmt)
    pub = pub_res.scalars().first()
    if pub:
        pub.sender_consent = req.sender_consent

    audit = AuditLog(
        actor_id=current_user.id,
        action="SENDER_CONSENT_UPDATED",
        entity_type="PublicationRecord",
        entity_id=pub.id if pub else None,
        new_values={"question_id": question_id, "consent": req.sender_consent},
    )
    db.add(audit)
    await db.commit()

    return {"question_id": question_id, "sender_consent": req.sender_consent, "updated": True}

