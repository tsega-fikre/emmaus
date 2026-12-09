"""
Tests for crash-safe Telegram webhook integration inside FastAPI.
"""
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.main import app
from app.models.models import ProcessedTelegramUpdate


def _sample_update(update_id: int) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": 1,
            "date": 1700000000,
            "chat": {"id": 123456, "type": "private"},
            "from": {"id": 123456, "is_bot": False, "first_name": "Test"},
            "text": "/start",
        },
    }


@pytest.mark.asyncio
async def test_webhook_rejects_missing_or_invalid_secret(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", "super_secret_webhook_token_1234567890")

    res_missing = await client.post(f"{settings.API_V1_STR}/telegram/webhook", json=_sample_update(1001))
    assert res_missing.status_code == 401

    res_invalid = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(1001),
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong_secret"},
    )
    assert res_invalid.status_code == 401


@pytest.mark.asyncio
async def test_webhook_valid_and_duplicate_update(client: AsyncClient, db_session: AsyncSession, monkeypatch):
    secret = "super_secret_webhook_token_1234567890"
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", secret)

    mock_bot = MagicMock()
    mock_dp = MagicMock()
    mock_dp.feed_update = AsyncMock()
    app.state.telegram_bot = mock_bot
    app.state.telegram_dp = mock_dp

    # First delivery -> processed and marked COMPLETED
    res1 = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(2001),
        headers={"X-Telegram-Bot-Api-Secret-Token": secret},
    )
    assert res1.status_code == 200
    assert res1.json()["ok"] is True
    assert mock_dp.feed_update.await_count == 1

    row = (await db_session.execute(
        select(ProcessedTelegramUpdate).where(ProcessedTelegramUpdate.update_id == 2001)
    )).scalars().first()
    assert row is not None
    assert row.status == "COMPLETED"

    # Duplicate delivery -> deduplicated, feed_update NOT called again
    res2 = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(2001),
        headers={"X-Telegram-Bot-Api-Secret-Token": secret},
    )
    assert res2.status_code == 200
    assert res2.json().get("deduplicated") is True
    assert mock_dp.feed_update.await_count == 1


@pytest.mark.asyncio
async def test_webhook_failed_and_stale_recovery(client: AsyncClient, db_session: AsyncSession, monkeypatch):
    secret = "super_secret_webhook_token_1234567890"
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", secret)

    mock_bot = MagicMock()
    mock_dp = MagicMock()
    mock_dp.feed_update = AsyncMock(side_effect=RuntimeError("Transient DB error"))
    app.state.telegram_bot = mock_bot
    app.state.telegram_dp = mock_dp

    # First attempt fails -> status becomes FAILED
    with pytest.raises(RuntimeError):
        await client.post(
            f"{settings.API_V1_STR}/telegram/webhook",
            json=_sample_update(3001),
            headers={"X-Telegram-Bot-Api-Secret-Token": secret},
        )

    row = (await db_session.execute(
        select(ProcessedTelegramUpdate).where(ProcessedTelegramUpdate.update_id == 3001)
    )).scalars().first()
    assert row is not None
    assert row.status == "FAILED"

    # Retry succeeds -> status becomes COMPLETED
    mock_dp.feed_update = AsyncMock()
    res_retry = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(3001),
        headers={"X-Telegram-Bot-Api-Secret-Token": secret},
    )
    assert res_retry.status_code == 200
    await db_session.refresh(row)
    assert row.status == "COMPLETED"

    # Simulate stale PROCESSING row from a crash
    db_session.add(ProcessedTelegramUpdate(
        update_id=3002,
        status="PROCESSING",
        created_at=datetime.now(timezone.utc) - timedelta(minutes=5),
    ))
    await db_session.commit()

    res_stale = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(3002),
        headers={"X-Telegram-Bot-Api-Secret-Token": secret},
    )
    assert res_stale.status_code == 200
    stale_row = (await db_session.execute(
        select(ProcessedTelegramUpdate).where(ProcessedTelegramUpdate.update_id == 3002)
    )).scalars().first()
    assert stale_row.status == "COMPLETED"


@pytest.mark.asyncio
async def test_question_telegram_update_id_idempotency(client: AsyncClient, db_session: AsyncSession):
    from app.models.models import Question

    # First submission with telegram_update_id=5001
    res1 = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={
            "sender_telegram_id": 777001,
            "question_text": "Idempotent question 1",
            "question_type": "TEXT",
            "topic_hint": "faith",
            "telegram_update_id": 5001,
        },
    )
    assert res1.status_code == 201
    q1_id = res1.json()["id"]

    # Retry with same telegram_update_id=5001 -> returns same question, no duplicate
    res2 = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={
            "sender_telegram_id": 777001,
            "question_text": "Idempotent question 1",
            "question_type": "TEXT",
            "topic_hint": "faith",
            "telegram_update_id": 5001,
        },
    )
    assert res2.status_code == 201
    assert res2.json()["id"] == q1_id

    # Different telegram_update_id=5002 -> creates a separate question
    res3 = await client.post(
        f"{settings.API_V1_STR}/questions/telegram",
        headers={"X-Bot-Service-Secret": settings.BOT_SERVICE_SECRET},
        json={
            "sender_telegram_id": 777001,
            "question_text": "Idempotent question 2",
            "question_type": "TEXT",
            "topic_hint": "faith",
            "telegram_update_id": 5002,
        },
    )
    assert res3.status_code == 201
    assert res3.json()["id"] != q1_id

    rows = (await db_session.execute(
        select(Question).where(Question.telegram_update_id == 5001)
    )).scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_webhook_lease_ownership_prevents_stale_overwrite(client: AsyncClient, db_session: AsyncSession, monkeypatch):
    """
    Request A claims update_id 6001, lease expires, Request B reclaims it with a new
    processing_token; when Request A finishes, it must NOT overwrite Request B's state.
    """
    secret = "super_secret_webhook_token_1234567890"
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", secret)

    mock_bot = MagicMock()
    mock_dp = MagicMock()
    app.state.telegram_bot = mock_bot
    app.state.telegram_dp = mock_dp

    async def slow_feed_update(_bot, _update):
        # Simulate lease expiration + Request B reclaiming the update while Request A is running
        from sqlalchemy import update as sa_update
        await db_session.execute(
            sa_update(ProcessedTelegramUpdate)
            .where(ProcessedTelegramUpdate.update_id == 6001)
            .values(processing_token="new-owner-token-b", status="PROCESSING")
        )
        await db_session.commit()

    mock_dp.feed_update = AsyncMock(side_effect=slow_feed_update)

    res = await client.post(
        f"{settings.API_V1_STR}/telegram/webhook",
        json=_sample_update(6001),
        headers={"X-Telegram-Bot-Api-Secret-Token": secret},
    )
    assert res.status_code == 200

    row = (await db_session.execute(
        select(ProcessedTelegramUpdate).where(ProcessedTelegramUpdate.update_id == 6001)
    )).scalars().first()
    assert row is not None
    # Request A's completion did NOT overwrite Request B's token or status
    assert row.processing_token == "new-owner-token-b"
    assert row.status == "PROCESSING"
