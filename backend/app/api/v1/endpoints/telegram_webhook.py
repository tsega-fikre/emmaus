"""
Telegram Webhook Endpoint for Aiogram 3 integration inside FastAPI.
"""
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select, update as sa_update, or_, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram.types import Update

from app.core.config import settings
from app.db.session import get_db
from app.models.models import ProcessedTelegramUpdate

router = APIRouter()

_STALE_PROCESSING_SECONDS = 120


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None, alias="X-Telegram-Bot-Api-Secret-Token"),
    db: AsyncSession = Depends(get_db),
):
    """
    Receive Telegram Bot API updates via webhook.
    Verifies X-Telegram-Bot-Api-Secret-Token in constant time and uses
    database-backed state (PROCESSING -> COMPLETED / FAILED) to prevent
    duplicate question creation while allowing safe recovery on crash.
    """
    expected_secret = settings.TELEGRAM_WEBHOOK_SECRET
    if not expected_secret or not x_telegram_bot_api_secret_token or not secrets.compare_digest(
        x_telegram_bot_api_secret_token, expected_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Telegram webhook secret",
        )

    bot = getattr(request.app.state, "telegram_bot", None)
    dp = getattr(request.app.state, "telegram_dp", None)
    if bot is None or dp is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram bot is not initialized",
        )

    payload = await request.json()
    update = Update.model_validate(payload)
    update_id = update.update_id

    # Claim update_id in DB before processing
    claim_token = str(uuid.uuid4())
    claimed = False
    try:
        db.add(ProcessedTelegramUpdate(update_id=update_id, status="PROCESSING", processing_token=claim_token))
        await db.commit()
        claimed = True
    except IntegrityError:
        await db.rollback()

    if not claimed:
        now = datetime.now(timezone.utc)
        stale_cutoff = now - timedelta(seconds=_STALE_PROCESSING_SECONDS)
        reclaim_stmt = (
            sa_update(ProcessedTelegramUpdate)
            .where(
                ProcessedTelegramUpdate.update_id == update_id,
                or_(
                    ProcessedTelegramUpdate.status == "FAILED",
                    and_(
                        ProcessedTelegramUpdate.status == "PROCESSING",
                        ProcessedTelegramUpdate.created_at < stale_cutoff,
                    ),
                ),
            )
            .values(status="PROCESSING", processing_token=claim_token, created_at=now)
            .returning(ProcessedTelegramUpdate.update_id)
        )
        reclaim_res = await db.execute(reclaim_stmt)
        reclaimed_id = reclaim_res.scalar_one_or_none()
        if reclaimed_id is not None:
            await db.commit()
        else:
            res = await db.execute(
                select(ProcessedTelegramUpdate).where(ProcessedTelegramUpdate.update_id == update_id)
            )
            existing = res.scalars().first()
            if existing and existing.status == "COMPLETED":
                return {"ok": True, "deduplicated": True}
            return {"ok": True, "in_progress": True}

    try:
        await dp.feed_update(bot, update)
    except Exception:
        await db.execute(
            sa_update(ProcessedTelegramUpdate)
            .where(
                ProcessedTelegramUpdate.update_id == update_id,
                ProcessedTelegramUpdate.processing_token == claim_token,
            )
            .values(status="FAILED")
        )
        await db.commit()
        raise

    await db.execute(
        sa_update(ProcessedTelegramUpdate)
        .where(
            ProcessedTelegramUpdate.update_id == update_id,
            ProcessedTelegramUpdate.processing_token == claim_token,
        )
        .values(status="COMPLETED", completed_at=datetime.now(timezone.utc))
    )
    await db.commit()

    return {"ok": True}
