"""
Isolated unit tests: consent prompt trigger from process_view_answer.

Covers:
1.  Successful delivery + confirmed no-record → prompt IS sent.
2.  Failed delivery → prompt NOT sent.
3.  Uncertain delivery → prompt NOT sent.
4.  Existing consent record (has_any_record=True) → prompt NOT sent (duplicate guard).
5.  Consent-status API raises an exception → prompt NOT sent (Fix 1).
6.  Consent-status API times out (httpx.TimeoutException) → prompt NOT sent (Fix 1).
7.  Two simultaneous requests for the same sender+question → prompt sent exactly once (Fix 2).
8.  Successful status lookup with no prior record → prompt IS sent (regression check).
9.  Grant callback → record_consent called with consent_given=True.
10. Decline callback → record_consent called with consent_given=False.
11. Withdrawal command → withdraw_consent called with correct question_id.
12. Answer displayed even when consent prompt raises (answer-first guarantee).

All network calls and aiogram internals are mocked.
No containers, no DB writes, no real Telegram messages.
"""

import asyncio
import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_message(text: str, from_user_id: int = 111, bot: object = None) -> MagicMock:
    """Build a minimal aiogram Message mock."""
    msg = MagicMock()
    msg.text = text
    msg.from_user = MagicMock()
    msg.from_user.id = from_user_id
    msg.from_user.full_name = "Test Sender"
    msg.answer = AsyncMock()
    msg.bot = bot or MagicMock()
    msg.bot.send_message = AsyncMock()
    return msg


def _make_state() -> MagicMock:
    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    state.get_data = AsyncMock(return_value={})
    state.update_data = AsyncMock()
    return state


def _make_q_data(
    answer_status: str = "APPROVED",
    delivery_status: str = "DELIVERED",
    has_sent_at: bool = True,
    question_id: str = "q-uuid-001",
    ticket_number: str = "TKT-2026-00001",
) -> dict:
    """Construct a minimal question data dict as returned by backend_client.get_question_by_ticket."""
    return {
        "id": question_id,
        "ticket_number": ticket_number,
        "status": "COMPLETED",
        "current_answer": {
            "id": "ans-uuid-001",
            "answer_status": answer_status,
            "delivery_status": delivery_status,
            "answer_text": "ምላሽ ጽሑፍ",
            "sent_at": "2026-01-15T10:30:00+00:00" if has_sent_at else None,
        },
    }


def _no_record_status(question_id: str = "q-uuid-001") -> dict:
    """Consent-status response meaning: API succeeded, no record exists."""
    return {"question_id": question_id, "has_consent": False, "has_any_record": False}


def _has_record_status(question_id: str = "q-uuid-001", has_consent: bool = True) -> dict:
    """Consent-status response meaning: API succeeded, a record already exists."""
    return {"question_id": question_id, "has_consent": has_consent, "has_any_record": True}


# ---------------------------------------------------------------------------
# Utility: clear the in-flight set before each test so tests are isolated.
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def clear_in_flight():
    from bot.app.handlers import sender
    sender._consent_prompt_in_flight.clear()
    yield
    sender._consent_prompt_in_flight.clear()


# ---------------------------------------------------------------------------
# TEST 1 — Successful delivery + confirmed no-record → prompt sent
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_successful_delivery_sends_consent_prompt():
    """
    API returns has_any_record=False → confirmed no prior record.
    Prompt must be sent exactly once.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED")
    msg = _make_message("TKT-2026-00001")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status())), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer message must be sent to the sender"
    mock_send_consent.assert_called_once()
    kw = mock_send_consent.call_args
    assert kw.kwargs.get("telegram_chat_id") == 111
    assert kw.kwargs.get("question_id") == "q-uuid-001"


# ---------------------------------------------------------------------------
# TEST 2 — Failed delivery → no prompt
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_failed_delivery_does_not_send_consent_prompt():
    """
    delivery_status == 'FAILED' — consent gate never reached.
    Sender still sees the answer text.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="FAILED", has_sent_at=False)
    msg = _make_message("TKT-2026-00002")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status())), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer must still be shown when delivery_status is FAILED"
    mock_send_consent.assert_not_called()


# ---------------------------------------------------------------------------
# TEST 3 — Uncertain delivery → no prompt
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_uncertain_delivery_does_not_send_consent_prompt():
    """
    delivery_status == 'UNCERTAIN' — consent gate never reached.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="UNCERTAIN", has_sent_at=False)
    msg = _make_message("TKT-2026-00003")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status())), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer must still be shown when delivery_status is UNCERTAIN"
    mock_send_consent.assert_not_called()


# ---------------------------------------------------------------------------
# TEST 4 — Existing consent record → no duplicate prompt
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_existing_consent_record_suppresses_prompt():
    """
    API returns has_any_record=True (grant, decline, or withdrawal all set this).
    Prompt must NOT be sent regardless of has_consent value.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED")
    msg = _make_message("TKT-2026-00004")
    state = _make_state()

    for has_consent_value in [True, False]:
        sender._consent_prompt_in_flight.clear()
        msg.answer.reset_mock()

        with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
             patch.object(sender.backend_client, "get_consent_status",
                          AsyncMock(return_value=_has_record_status(has_consent=has_consent_value))), \
             patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
             patch("bot.app.handlers.consent.send_consent_prompt",
                   new_callable=AsyncMock) as mock_send_consent:

            await sender.process_view_answer(msg, state)

        assert msg.answer.called, "Answer must still be shown"
        mock_send_consent.assert_not_called(), \
            f"Prompt must not be sent when has_consent={has_consent_value} and has_any_record=True"


# ---------------------------------------------------------------------------
# TEST 5 — Consent-status API raises Exception → no prompt  (Fix 1)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_consent_status_api_failure_suppresses_prompt():
    """
    If get_consent_status() raises any exception, the unknown state must
    suppress the prompt.  The answer must still be shown.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED")
    msg = _make_message("TKT-2026-00005")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(side_effect=Exception("Backend connection refused"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer must still be shown despite API failure"
    mock_send_consent.assert_not_called(), \
        "Prompt must NOT be sent when consent-status API raises an exception"


# ---------------------------------------------------------------------------
# TEST 6 — Consent-status API timeout → no prompt  (Fix 1)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_consent_status_api_timeout_suppresses_prompt():
    """
    httpx.TimeoutException from get_consent_status() must suppress the prompt.
    The answer must still be shown.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED")
    msg = _make_message("TKT-2026-00006")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(side_effect=httpx.TimeoutException("Read timed out"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer must still be shown despite timeout"
    mock_send_consent.assert_not_called(), \
        "Prompt must NOT be sent when consent-status API times out"


# ---------------------------------------------------------------------------
# TEST 7 — Two simultaneous requests → prompt sent exactly once  (Fix 2)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_concurrent_requests_send_prompt_exactly_once():
    """
    Two concurrent process_view_answer calls for the same (user_id, question_id)
    must result in send_consent_prompt being called exactly once.

    The in-process deduplication key (_consent_prompt_in_flight) must block
    the second coroutine while the first is still awaiting send_consent_prompt.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(
        answer_status="APPROVED",
        delivery_status="DELIVERED",
        question_id="q-concurrent-001",
    )

    msg1 = _make_message("TKT-2026-CONC1", from_user_id=777)
    msg2 = _make_message("TKT-2026-CONC1", from_user_id=777)  # same user, same ticket
    state1 = _make_state()
    state2 = _make_state()

    prompt_call_count = 0

    async def _slow_send_consent_prompt(**kwargs):
        nonlocal prompt_call_count
        prompt_call_count += 1
        # Yield to the event loop so the second coroutine gets a chance to run
        # while the first is still "in flight".
        await asyncio.sleep(0)

    with patch.object(sender.backend_client, "get_question_by_ticket",
                      AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status("q-concurrent-001"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               side_effect=_slow_send_consent_prompt):

        await asyncio.gather(
            sender.process_view_answer(msg1, state1),
            sender.process_view_answer(msg2, state2),
        )

    assert prompt_call_count == 1, (
        f"Concurrent requests must send the consent prompt exactly once, "
        f"but it was sent {prompt_call_count} times."
    )


# ---------------------------------------------------------------------------
# TEST 8 — Regression: no-record status still sends prompt
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_confirmed_no_record_sends_prompt():
    """
    Regression guard: when get_consent_status explicitly returns
    has_any_record=False, the prompt IS sent.
    This validates the new confirmed_no_record check is not over-restrictive.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED",
                          question_id="q-norec-001")
    msg = _make_message("TKT-2026-00008")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status("q-norec-001"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               new_callable=AsyncMock) as mock_send_consent:

        await sender.process_view_answer(msg, state)

    mock_send_consent.assert_called_once()


# ---------------------------------------------------------------------------
# TEST 9 — Grant callback records consent_given=True
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_grant_callback_records_consent():
    """
    Pressing the grant button calls record_consent with consent_given=True
    and edits the message with a success confirmation.
    """
    from bot.app.handlers import consent as consent_handler

    callback = MagicMock()
    callback.data = "consent_grant:q-uuid-grant-001"
    callback.from_user = MagicMock()
    callback.from_user.id = 222
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.edit_text = AsyncMock()

    success_result = {"success": True, "idempotent": False, "consent_record_id": "rec-001"}

    with patch("bot.app.handlers.consent.get_user_language", return_value="am"), \
         patch.object(consent_handler.backend_client, "record_consent",
                      AsyncMock(return_value=success_result)) as mock_record:

        await consent_handler.callback_consent_grant(callback)

    mock_record.assert_called_once_with(
        telegram_id=222,
        question_id="q-uuid-grant-001",
        consent_given=True,
        language="am",
    )
    callback.message.edit_text.assert_called_once()
    assert "✅" in callback.message.edit_text.call_args.args[0]


# ---------------------------------------------------------------------------
# TEST 10 — Decline callback records consent_given=False
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_decline_callback_records_refusal():
    """
    Pressing the decline button calls record_consent with consent_given=False
    and edits the message with a neutral confirmation.
    """
    from bot.app.handlers import consent as consent_handler

    callback = MagicMock()
    callback.data = "consent_decline:q-uuid-decline-001"
    callback.from_user = MagicMock()
    callback.from_user.id = 333
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.edit_text = AsyncMock()

    with patch("bot.app.handlers.consent.get_user_language", return_value="en"), \
         patch.object(consent_handler.backend_client, "record_consent",
                      AsyncMock(return_value={"success": True})) as mock_record:

        await consent_handler.callback_consent_decline(callback)

    mock_record.assert_called_once_with(
        telegram_id=333,
        question_id="q-uuid-decline-001",
        consent_given=False,
        language="en",
    )
    callback.message.edit_text.assert_called_once()
    assert "✅" in callback.message.edit_text.call_args.args[0]


# ---------------------------------------------------------------------------
# TEST 11 — Withdrawal command calls withdraw_consent
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_withdrawal_command_calls_withdraw_consent():
    """
    /withdraw_consent TKT-2026-99999 resolves the question_id from backend,
    then calls withdraw_consent with the correct question_id.
    """
    from bot.app.handlers import consent as consent_handler

    msg = _make_message("/withdraw_consent TKT-2026-99999", from_user_id=444)
    msg.text = "/withdraw_consent TKT-2026-99999"

    q_data = {"id": "q-uuid-withdraw-001", "ticket_number": "TKT-2026-99999"}
    withdraw_result = {"success": True, "withdrawn": True, "consent_record_id": "rec-withdraw-001"}

    with patch("bot.app.handlers.consent.get_user_language", return_value="am"), \
         patch.object(consent_handler.backend_client, "get_question_by_ticket",
                      AsyncMock(return_value=q_data)), \
         patch.object(consent_handler.backend_client, "withdraw_consent",
                      AsyncMock(return_value=withdraw_result)) as mock_withdraw:

        await consent_handler.cmd_withdraw_consent(msg)

    mock_withdraw.assert_called_once_with(
        telegram_id=444,
        question_id="q-uuid-withdraw-001",
        reason="Sender requested withdrawal via bot command",
    )
    msg.answer.assert_called_once()
    assert "✅" in msg.answer.call_args.args[0]


# ---------------------------------------------------------------------------
# TEST 12 — Answer displayed even when consent prompt raises
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_answer_delivered_even_if_consent_prompt_raises():
    """
    If send_consent_prompt raises (e.g. Telegram rate limit), the answer message
    was already sent and must not be un-done. The exception must be swallowed.
    """
    from bot.app.handlers import sender

    q_data = _make_q_data(answer_status="APPROVED", delivery_status="DELIVERED")
    msg = _make_message("TKT-2026-00012")
    state = _make_state()

    with patch.object(sender.backend_client, "get_question_by_ticket", AsyncMock(return_value=q_data)), \
         patch.object(sender.backend_client, "get_consent_status",
                      AsyncMock(return_value=_no_record_status())), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"), \
         patch("bot.app.handlers.consent.send_consent_prompt",
               AsyncMock(side_effect=Exception("Telegram flood control"))):

        # Must not raise
        await sender.process_view_answer(msg, state)

    assert msg.answer.called, "Answer must have been shown before the consent prompt error"
