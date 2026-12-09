from typing import Optional
import os
import logging
import httpx
from celery import Celery
from app.core.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "expert_platform_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


def mask_chat_id(chat_id: str | int | None) -> str:
    """
    Masks Telegram chat_id for safe logging without exposing full user IDs.
    Examples:
      '7766554433' -> '77******33'
      '123456'     -> '12**56'
      '1234'       -> '****'
    """
    if not chat_id:
        return "****"
    s = str(chat_id).strip()
    if len(s) <= 4:
        return "****"
    return s[:2] + "*" * (len(s) - 4) + s[-2:]


def _run_async_db(coro_fn):
    """
    Helper to safely execute an asynchronous database coroutine from synchronous Celery worker.
    Handles existing running event loops in thread pools or tests.
    """
    import asyncio
    import concurrent.futures

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(coro_fn())).result()
    else:
        return asyncio.run(coro_fn())


def _record_answer_delivery_success(answer_id: str) -> None:
    """
    Updates answer.sent_at to current UTC timestamp upon confirmed Telegram delivery.
    Retained for backward compatibility.
    """
    from datetime import datetime, timezone
    from sqlalchemy import update
    from app.models.models import Answer

    async def _async_update():
        from app.db.session import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            now = datetime.now(timezone.utc)
            await session.execute(
                update(Answer)
                .where(Answer.id == answer_id)
                .values(sent_at=now, delivery_status="DELIVERED")
            )
            await session.commit()

    try:
        _run_async_db(_async_update)
    except Exception as exc:
        logger.error("Failed to record confirmed answer delivery for answer_id=%s: %s", answer_id, exc)


def _record_answer_delivery_uncertain(answer_id: str, error_detail: str) -> None:
    """
    Updates answer.delivery_status to UNCERTAIN upon timeout or ambiguous delivery outcome.
    Prevents silent automated duplicate delivery. Retained for backward compatibility.
    """
    from sqlalchemy import update
    from app.models.models import Answer

    async def _async_update():
        from app.db.session import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(Answer)
                .where(Answer.id == answer_id)
                .values(delivery_status="UNCERTAIN")
            )
            await session.commit()

    try:
        _run_async_db(_async_update)
    except Exception as exc:
        logger.error("Failed to record uncertain delivery for answer_id=%s: %s", answer_id, exc)


@celery_app.task(
    name="send_telegram_notification",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def send_telegram_notification(self, chat_id: str, message: str, answer_id: Optional[str] = None):
    """
    Background worker task to dispatch Telegram messages with retry, exponential backoff,
    and structured error handling for network failures or Telegram rate limits.
    Masks chat_id in logs and sets answer.sent_at only on confirmed successful delivery.
    Enforces atomic delivery claims and uncertain-outcome handling to prevent duplicate delivery.
    """
    masked = mask_chat_id(chat_id)
    bot_token = settings.TELEGRAM_BOT_TOKEN

    claim_token = None
    if answer_id:
        def _do_claim():
            from app.db.session import AsyncSessionLocal
            from app.services.delivery_service import acquire_delivery_claim

            async def _coro():
                async with AsyncSessionLocal() as session:
                    return await acquire_delivery_claim(session, answer_id, force_redeliver=False)

            return _run_async_db(_coro)

        try:
            acquired, claim_token, status_code, _ = _do_claim()
            if not acquired:
                logger.info(
                    "Telegram worker notification skipped for answer_id=%s (chat_id=%s): status=%s",
                    answer_id,
                    masked,
                    status_code,
                )
                return {"status": "skipped", "reason": f"Delivery claim not acquired: {status_code}"}
        except Exception as exc:
            logger.error(
                "Failed to acquire delivery claim in worker for answer_id=%s: %s",
                answer_id,
                exc,
            )
            return {"status": "error", "error": f"Claim error: {exc}"}

    def _do_finalize(outcome: str, err: Optional[str] = None):
        if not (answer_id and claim_token):
            return
        from app.db.session import AsyncSessionLocal
        from app.services.delivery_service import finalize_delivery

        async def _coro():
            async with AsyncSessionLocal() as session:
                return await finalize_delivery(session, answer_id, claim_token, outcome, error_detail=err)

        try:
            _run_async_db(_coro)
        except Exception as exc:
            logger.error("Failed to finalize delivery claim in worker for answer_id=%s: %s", answer_id, exc)

    if not bot_token or "placeholder" in bot_token:
        logger.info("Telegram notification skipped: placeholder bot token configured for chat_id=%s.", masked)
        _do_finalize("FAILED", "Placeholder bot token")
        return {"status": "skipped", "reason": "Placeholder bot token"}

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": str(chat_id), "text": message, "parse_mode": "HTML"}

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, json=payload)
            if resp.status_code == 200:
                logger.info("Telegram message successfully delivered to chat_id=%s", masked)
                _do_finalize("DELIVERED")
                return {"status": "sent", "status_code": 200}
            elif resp.status_code == 429:
                retry_after = int(resp.json().get("parameters", {}).get("retry_after", 5))
                logger.warning("Telegram rate-limited (429) for chat_id=%s, retrying after %ds...", masked, retry_after)
                _do_finalize("FAILED", "Rate limit 429")
                raise self.retry(countdown=retry_after)
            elif resp.status_code == 504:
                logger.error("Telegram gateway timeout (504) for chat_id=%s. Outcome uncertain; automatic retry suppressed.", masked)
                _do_finalize("UNCERTAIN", "HTTP 504 Gateway Timeout")
                return {"status": "uncertain", "status_code": 504, "error": "Gateway Timeout"}
            elif resp.status_code in [500, 502, 503]:
                logger.warning("Telegram server error (%d) for chat_id=%s, retrying...", resp.status_code, masked)
                _do_finalize("FAILED", f"Server error {resp.status_code}")
                raise self.retry(countdown=5 * (2 ** self.request.retries))
            else:
                logger.error("Telegram API rejected message for chat_id=%s (status %d): %s", masked, resp.status_code, resp.text)
                _do_finalize("FAILED", f"Rejected status {resp.status_code}")
                return {"status": "rejected", "status_code": resp.status_code, "error": resp.text}
    except httpx.TimeoutException as exc:
        logger.error("Telegram timeout for chat_id=%s: %s. Outcome uncertain; automatic retry suppressed to prevent duplicate delivery.", masked, exc)
        _do_finalize("UNCERTAIN", str(exc))
        return {"status": "uncertain", "error": str(exc)}
    except httpx.RequestError as exc:
        logger.warning("Telegram network error for chat_id=%s: %s. Retrying attempt %d/3...", masked, exc, self.request.retries + 1)
        _do_finalize("FAILED", str(exc))
        raise self.retry(exc=exc, countdown=5 * (2 ** self.request.retries))
    except Exception as e:
        logger.error("Unexpected Telegram dispatch error for chat_id=%s: %s", masked, e)
        _do_finalize("UNCERTAIN", str(e))
        return {"status": "error", "error": str(e)}

