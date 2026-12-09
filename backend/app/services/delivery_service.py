"""
EMMAUS Platform — Telegram Answer Delivery Claim & Concurrency Service.

Ensures atomic, persistent single-delivery claims, stale-claim protection,
and strict uncertain-outcome handling to prevent duplicate Telegram deliveries.
"""
from datetime import datetime, timezone
from typing import Optional, Tuple
import logging
import uuid
from sqlalchemy import select, update, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Answer

logger = logging.getLogger(__name__)

# A delivery claim is considered active for 60 seconds.
# Since Telegram HTTP client timeouts are strictly 10.0 seconds, any active
# request will complete within <= 10 seconds.
CLAIM_TIMEOUT_SECONDS = 60


async def acquire_delivery_claim(
    session: AsyncSession,
    answer_id: str,
    force_redeliver: bool = False,
) -> Tuple[bool, Optional[str], str, Optional[Answer]]:
    """
    Atomically acquire a persistent delivery claim for a given answer.

    Returns:
        (acquired: bool, claim_token: Optional[str], status_code: str, answer: Optional[Answer])

    Status codes:
        - "CLAIMED": Claim acquired successfully. Proceed to dispatch.
        - "IN_PROGRESS": An active request currently holds the claim. Reject competing request.
        - "SKIPPED_ALREADY_SENT": Answer was already delivered (sent_at is set) and force_redeliver is False.
        - "UNCERTAIN": Answer delivery outcome is uncertain (e.g. timeout / 504).
          Requires explicit force_redeliver override after manual verification.
        - "NOT_FOUND": Answer does not exist.
        - "NOT_APPROVED": Answer is not in APPROVED status.
    """
    stmt = select(Answer).where(Answer.id == answer_id)
    res = await session.execute(stmt)
    answer = res.scalars().first()
    if not answer:
        return False, None, "NOT_FOUND", None

    if answer.answer_status != "APPROVED":
        return False, None, "NOT_APPROVED", answer

    now = datetime.now(timezone.utc)

    # 1. Duplicate prevention: If already delivered and force_redeliver is False, skip
    if not force_redeliver and answer.sent_at is not None:
        return False, None, "SKIPPED_ALREADY_SENT", answer

    # 2. An active CLAIMED delivery MUST reject ALL competing requests, INCLUDING force_redeliver=True!
    if answer.delivery_status == "CLAIMED":
        claimed_age = (now - answer.delivery_claimed_at).total_seconds() if answer.delivery_claimed_at else 0
        if claimed_age < CLAIM_TIMEOUT_SECONDS:
            logger.warning(
                "Delivery claim collision for answer_id=%s (age=%.1fs). Active in-flight request rejected.",
                answer_id,
                claimed_age,
            )
            return False, None, "IN_PROGRESS", answer
        else:
            # Stale claim (>60s): previous worker died/hung without clean success or failure.
            # Mark UNCERTAIN to prevent silent duplicate delivery.
            logger.warning(
                "Stale delivery claim detected for answer_id=%s (age=%.1fs). Marking UNCERTAIN.",
                answer_id,
                claimed_age,
            )
            answer.delivery_status = "UNCERTAIN"
            answer.delivery_claim_token = None
            await session.commit()
            return False, None, "UNCERTAIN", answer

    # 3. Uncertain outcome guard: force_redeliver=False is blocked if UNCERTAIN
    if not force_redeliver and answer.delivery_status == "UNCERTAIN":
        logger.warning(
            "Delivery rejected for answer_id=%s: status is UNCERTAIN. Automatic retry blocked.",
            answer_id,
        )
        return False, None, "UNCERTAIN", answer

    # 4. Atomic single-statement claim acquisition
    claim_token = str(uuid.uuid4())

    status_conditions = [
        Answer.delivery_status.is_(None),
        Answer.delivery_status.in_(["PENDING", "FAILED"]),
    ]
    # If force_redeliver is True, allow overriding UNCERTAIN or DELIVERED.
    # CRITICAL: "CLAIMED" is NEVER in this list, guaranteeing active claims can never be overridden!
    if force_redeliver:
        status_conditions.append(Answer.delivery_status.in_(["UNCERTAIN", "DELIVERED"]))

    claim_conditions = [
        Answer.id == answer_id,
        or_(*status_conditions),
    ]
    if not force_redeliver:
        claim_conditions.append(Answer.sent_at.is_(None))

    claim_stmt = (
        update(Answer)
        .where(*claim_conditions)
        .values(
            delivery_status="CLAIMED",
            delivery_claimed_at=now,
            delivery_claim_token=claim_token,
        )
    )
    claim_res = await session.execute(claim_stmt)
    await session.commit()

    if claim_res.rowcount == 0:
        # Atomic race lost: another concurrent request claimed it first
        refreshed = (await session.execute(select(Answer).where(Answer.id == answer_id))).scalars().first()
        if refreshed and refreshed.sent_at is not None and not force_redeliver:
            return False, None, "SKIPPED_ALREADY_SENT", refreshed
        return False, None, "IN_PROGRESS", refreshed

    # Re-fetch answer with claim active
    await session.refresh(answer)
    return True, claim_token, "CLAIMED", answer


async def finalize_delivery(
    session: AsyncSession,
    answer_id: str,
    claim_token: str,
    outcome: str,
    error_detail: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Finalizes an in-flight delivery claim.
    outcome must be: 'DELIVERED', 'FAILED', or 'UNCERTAIN'.
    Applies changes ONLY if answer.delivery_claim_token == claim_token.
    """
    now = datetime.now(timezone.utc)

    if outcome == "DELIVERED":
        fin_stmt = (
            update(Answer)
            .where(Answer.id == answer_id, Answer.delivery_claim_token == claim_token)
            .values(
                sent_at=now,
                delivery_status="DELIVERED",
                delivery_claim_token=None,
            )
        )
    elif outcome == "UNCERTAIN":
        fin_stmt = (
            update(Answer)
            .where(Answer.id == answer_id, Answer.delivery_claim_token == claim_token)
            .values(
                delivery_status="UNCERTAIN",
                delivery_claim_token=None,
            )
        )
    else:  # FAILED
        fin_stmt = (
            update(Answer)
            .where(Answer.id == answer_id, Answer.delivery_claim_token == claim_token)
            .values(
                delivery_status="FAILED",
                delivery_claim_token=None,
            )
        )

    res = await session.execute(fin_stmt)
    await session.commit()

    if res.rowcount == 0:
        logger.error(
            "Finalize failed for answer_id=%s with token=%s: Claim token superseded or expired!",
            answer_id,
            claim_token,
        )
        return False, "SUPERSEDED"

    return True, outcome
