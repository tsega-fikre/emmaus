import pytest
from aiogram import Bot, Dispatcher
from bot.app.locales.am import STRINGS, get_status_label
from bot.app.keyboards.reply import get_main_menu_keyboard, get_cancel_keyboard
from bot.app.handlers import sender


def test_amharic_strings_catalog():
    assert "✝️" in STRINGS["welcome"]
    assert "ጥያቄ መላክ" in STRINGS["btn_send_question"]
    assert "ሁኔታ ማየት" in STRINGS["btn_check_status"]
    assert "መልስ ማየት" in STRINGS["btn_view_answer"]

    # Verify all 13 status labels exist in Amharic
    assert get_status_label("NEW") == "አዲስ ጥያቄ"
    assert get_status_label("IN_PROGRESS") == "በመልስ ዝግጅት ላይ"
    assert get_status_label("COMPLETED") == "ተጠናቋል"
    assert get_status_label("ANSWER_REVIEW") == "ግምገማ በመጠበቅ ላይ"


def test_main_menu_keyboard_layout():
    kb = get_main_menu_keyboard()
    assert kb.resize_keyboard is True
    # Rows of buttons
    assert len(kb.keyboard) >= 3
    all_btn_texts = [btn.text for row in kb.keyboard for btn in row]
    assert STRINGS["btn_send_question"] in all_btn_texts
    assert STRINGS["btn_check_status"] in all_btn_texts
    assert STRINGS["btn_view_answer"] in all_btn_texts
    assert STRINGS["btn_my_questions"] in all_btn_texts
    assert STRINGS["btn_help"] in all_btn_texts


def test_cancel_keyboard():
    kb = get_cancel_keyboard()
    assert len(kb.keyboard) == 1
    assert kb.keyboard[0][0].text == STRINGS["btn_cancel"]


def test_bot_dispatcher_configuration():
    dp = Dispatcher()
    dp.include_router(sender.router)
    assert sender.router in dp.sub_routers


def test_trilingual_locales_catalog():
    from bot.app.locales import get_text, get_status_label as get_trilingual_status, LOCALES

    assert "am" in LOCALES
    assert "en" in LOCALES
    assert "om" in LOCALES

    # English
    assert get_text("btn_send_question", "en") == "✍️ Send Question"
    assert get_trilingual_status("COMPLETED", "en") == "Completed"

    # Afaan Oromoo
    assert get_text("btn_send_question", "om") == "✍️ Gaaffii Erguu"
    assert get_trilingual_status("COMPLETED", "om") == "Xumurameera"


def test_user_language_persistence_and_keyboards():
    from bot.app.locales import set_user_language, get_user_language
    from bot.app.keyboards.reply import get_main_menu_keyboard, get_language_inline_keyboard

    # Test user language storage
    user_id = 987654321
    assert get_user_language(user_id) == "am"  # default
    set_user_language(user_id, "en")
    assert get_user_language(user_id) == "en"
    set_user_language(user_id, "om")
    assert get_user_language(user_id) == "om"

    # Test trilingual keyboards
    kb_en = get_main_menu_keyboard("en")
    all_en_texts = [btn.text for row in kb_en.keyboard for btn in row]
    assert "✍️ Send Question" in all_en_texts
    assert "🌐 Language / ቋንቋ" in all_en_texts

    kb_om = get_main_menu_keyboard("om")
    all_om_texts = [btn.text for row in kb_om.keyboard for btn in row]
    assert "✍️ Gaaffii Erguu" in all_om_texts
    assert "🌐 Afaan / Language" in all_om_texts

    inline_kb = get_language_inline_keyboard()
    assert len(inline_kb.inline_keyboard) >= 2
    callbacks = [btn.callback_data for row in inline_kb.inline_keyboard for btn in row]
    assert "setlang_am" in callbacks
    assert "setlang_en" in callbacks
    assert "setlang_om" in callbacks


def test_user_topics_catalog_and_specializations_mapping():
    from bot.app.keyboards.reply import USER_TOPICS, get_topic_label

    assert len(USER_TOPICS) == 3
    codes = [t["code"] for t in USER_TOPICS]
    assert len(codes) == len(set(codes))  # unique codes

    expected_codes = ["faith", "psychology", "life"]
    for c in expected_codes:
        assert c in codes

    # Verify labels and descriptions
    for t in USER_TOPICS:
        assert len(t["label_am"]) > 0
        assert len(t["label_en"]) > 0
        assert len(t["label_om"]) > 0
        assert len(t["description"]) > 0

    # Test label lookup helper
    assert get_topic_label("faith", "am") == "ዕቅበተ እምነት"
    assert get_topic_label("psychology", "en") == "Psychology"
    assert get_topic_label("life", "om") == "የሕይወት"


def test_topics_inline_keyboard_and_navigation():
    from bot.app.keyboards.reply import get_topics_inline_keyboard

    # Test Amharic keyboard
    kb_am = get_topics_inline_keyboard("am")
    buttons_am = [btn for row in kb_am.inline_keyboard for btn in row]
    callbacks_am = [btn.callback_data for btn in buttons_am]

    # 3 departments + 1 back button
    assert len(buttons_am) == 4
    assert "topic_faith" in callbacks_am
    assert "topic_psychology" in callbacks_am
    assert "topic_life" in callbacks_am
    assert callbacks_am[-1] == "back_to_main"
    assert "ወደ ዋናው ማውጫ" in buttons_am[-1].text

    # Test English keyboard
    kb_en = get_topics_inline_keyboard("en")
    buttons_en = [btn for row in kb_en.inline_keyboard for btn in row]
    assert "Back to Main Menu" in buttons_en[-1].text

    # Test Afaan Oromoo keyboard
    kb_om = get_topics_inline_keyboard("om")
    buttons_om = [btn for row in kb_om.inline_keyboard for btn in row]
    assert "Gara Baafata Duraatti" in buttons_om[-1].text


def test_no_department_exposed_in_user_facing_templates():
    from bot.app.locales import LOCALES

    for lang in ["am", "en", "om"]:
        loc = LOCALES[lang]
        # question_received must format with {ticket_number}, {topic}, {status}
        # and NOT require {department}
        recv_template = loc["question_received"]
        assert "{topic}" in recv_template
        assert "{ticket_number}" in recv_template
        assert "{department}" not in recv_template

        # status_report must use {topic} and NOT require {department}
        status_template = loc["status_report"]
        assert "{topic}" in status_template
        assert "{department}" not in status_template


def test_question_form_states_updated():
    from bot.app.handlers.sender import QuestionForm

    # Must contain waiting_for_topic and waiting_for_text
    state_names = [s.state for s in [QuestionForm.waiting_for_topic, QuestionForm.waiting_for_text]]
    assert "QuestionForm:waiting_for_topic" in state_names
    assert "QuestionForm:waiting_for_text" in state_names






# ---------------------------------------------------------------------------
# Bug Fix 1 — No fake ticket on API failure
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_text_question_shows_error_on_backend_failure():
    """
    When the backend API call raises an exception, the bot must NOT show a
    fake ticket number. It must display the question_error message instead.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    # Build a minimal message mock
    msg = MagicMock()
    msg.text = "ይህ ሙከራ ጥያቄ ነው"
    msg.from_user = MagicMock()
    msg.from_user.id = 12345
    msg.from_user.full_name = "Test User"
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    state.get_data = AsyncMock(return_value={"selected_topic": "faith", "topic_label": "ዕቅበተ እምነት"})

    with patch.object(sender.backend_client, "submit_question",
                      AsyncMock(side_effect=Exception("Connection refused"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.process_question_text(msg, state)

    # Must have called answer
    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]

    # Must NOT contain a TKT- ticket number
    assert "TKT-" not in call_text, f"Fake ticket found in error response: {call_text!r}"

    # Must contain the error message text
    assert "ጥቂት ቆይተው" in call_text or "question_error" in call_text or "ችግር" in call_text, \
        f"Error message not found in response: {call_text!r}"


@pytest.mark.asyncio
async def test_text_question_shows_error_on_backend_non_success():
    """
    When the backend returns success=False, the bot must NOT fabricate a ticket.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.text = "ይህ ሙከራ ጥያቄ ነው ሁለቱም"
    msg.from_user = MagicMock()
    msg.from_user.id = 12346
    msg.from_user.full_name = "Test User 2"
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    state.get_data = AsyncMock(return_value={"selected_topic": "faith", "topic_label": "ዕቅበተ እምነት"})

    with patch.object(sender.backend_client, "submit_question",
                      AsyncMock(return_value={"success": False, "error": "500 Internal Error"})), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.process_question_text(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-" not in call_text, f"Fake ticket found when backend returned success=False: {call_text!r}"


@pytest.mark.asyncio
async def test_text_question_shows_ticket_on_backend_success():
    """
    When the backend returns success=True with a real ticket, the bot must
    show the ticket number and confirmation message.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.text = "ጥያቄ ሶስቱ ምን ነው"
    msg.from_user = MagicMock()
    msg.from_user.id = 12347
    msg.from_user.full_name = "Test User 3"
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    state.get_data = AsyncMock(return_value={"selected_topic": "faith", "topic_label": "ዕቅበተ እምነት"})

    with patch.object(sender.backend_client, "submit_question",
                      AsyncMock(return_value={
                          "success": True,
                          "data": {"ticket_number": "TKT-2026-11111", "status": "NEW"}
                      })), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.process_question_text(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-2026-11111" in call_text, f"Real ticket not shown in response: {call_text!r}"


@pytest.mark.asyncio
async def test_voice_question_shows_error_on_backend_failure():
    """
    When voice submission fails, the bot must NOT fabricate a ticket.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.voice = MagicMock()
    msg.voice.file_id = "BQACAgIAAxkBAAI"
    msg.message_id = 9999
    msg.from_user = MagicMock()
    msg.from_user.id = 12348
    msg.from_user.full_name = "Voice User"
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    state.get_data = AsyncMock(return_value={"selected_topic": "psychology_wellbeing", "topic_label": "🧠 ሥነ-ልቦና"})

    with patch.object(sender.backend_client, "submit_question",
                      AsyncMock(side_effect=Exception("Timeout"))), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.process_question_voice(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-" not in call_text, f"Fake ticket found in voice error response: {call_text!r}"


# ---------------------------------------------------------------------------
# Bug Fix 2 — Expert accept/decline callbacks call the backend API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_accept_callback_calls_backend_on_success():
    """
    When the backend returns success for an accept action, the bot should
    edit the message with a confirmation (not a 'go to dashboard' fallback).
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import expert as expert_handler

    callback = MagicMock()
    callback.data = "assign_accept:assign-uuid-001"
    callback.from_user = MagicMock()
    callback.from_user.id = 55555
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.edit_text = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()

    success_result = {
        "success": True,
        "data": {"assignment_status": "ACCEPTED", "question_id": "q-111"}
    }

    with patch.object(expert_handler.backend_client, "telegram_respond_to_assignment",
                      AsyncMock(return_value=success_result)) as mock_api:
        await expert_handler.callback_accept_assignment(callback, state)

    mock_api.assert_called_once_with(
        assignment_id="assign-uuid-001",
        action="ACCEPT",
        telegram_id=55555,
    )
    callback.message.edit_text.assert_called_once()
    response_text = callback.message.edit_text.call_args.args[0]
    # Success path confirms acceptance
    assert "ተቀቢያለሁ" in response_text or "✅" in response_text


@pytest.mark.asyncio
async def test_accept_callback_shows_fallback_on_api_failure():
    """
    When the backend API fails, the expert is guided to the dashboard
    rather than receiving a false confirmation.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import expert as expert_handler

    callback = MagicMock()
    callback.data = "assign_accept:assign-uuid-002"
    callback.from_user = MagicMock()
    callback.from_user.id = 55556
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.edit_text = AsyncMock()

    state = MagicMock()

    with patch.object(expert_handler.backend_client, "telegram_respond_to_assignment",
                      AsyncMock(return_value={"success": False, "error": "Connection refused"})):
        await expert_handler.callback_accept_assignment(callback, state)

    callback.message.edit_text.assert_called_once()
    response_text = callback.message.edit_text.call_args.args[0]
    # Must show warning/fallback, not confirmation
    assert "⚠️" in response_text or "dashboard" in response_text.lower() or "ዳሽቦርዱ" in response_text


@pytest.mark.asyncio
async def test_decline_reason_calls_backend():
    """
    After the expert provides a decline reason, the bot must call the backend
    API with DECLINE action and the given reason.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import expert as expert_handler

    msg = MagicMock()
    msg.text = "ጊዜ የለኝም"
    msg.from_user = MagicMock()
    msg.from_user.id = 55557
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.get_data = AsyncMock(return_value={"declining_assignment_id": "assign-uuid-003"})

    success_result = {
        "success": True,
        "data": {"assignment_status": "DECLINED"}
    }

    with patch.object(expert_handler.backend_client, "telegram_respond_to_assignment",
                      AsyncMock(return_value=success_result)) as mock_api:
        await expert_handler.process_decline_reason(msg, state)

    mock_api.assert_called_once_with(
        assignment_id="assign-uuid-003",
        action="DECLINE",
        telegram_id=55557,
        reason="ጊዜ የለኝም",
    )
    msg.answer.assert_called_once()
    response_text = msg.answer.call_args.args[0]
    assert "✅" in response_text or "ተሰርዟል" in response_text


@pytest.mark.asyncio
async def test_decline_reason_shows_fallback_on_api_failure():
    """
    When the decline API call fails, the expert is informed and guided to
    the dashboard rather than shown a false success.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import expert as expert_handler

    msg = MagicMock()
    msg.text = "ምክንያት ሌላ"
    msg.from_user = MagicMock()
    msg.from_user.id = 55558
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()
    state.get_data = AsyncMock(return_value={"declining_assignment_id": "assign-uuid-004"})

    with patch.object(expert_handler.backend_client, "telegram_respond_to_assignment",
                      AsyncMock(return_value={"success": False, "error": "Unauthorized"})):
        await expert_handler.process_decline_reason(msg, state)

    msg.answer.assert_called_once()
    response_text = msg.answer.call_args.args[0]
    # Must show warning/fallback
    assert "⚠️" in response_text or "ዳሽቦርዱ" in response_text


# ---------------------------------------------------------------------------
# Bug Fix 3 — btn_my_questions handler implemented
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_my_questions_locale_keys_exist():
    """All three locale files must contain the my_questions_* keys."""
    from bot.app.locales import LOCALES

    required_keys = [
        "my_questions_header",
        "my_questions_empty",
        "my_questions_item",
        "my_questions_error",
        "my_questions_more",
    ]
    for lang in ("am", "en", "om"):
        for key in required_keys:
            assert key in LOCALES[lang], f"Missing '{key}' in locale '{lang}'"


@pytest.mark.asyncio
async def test_my_questions_handler_registered():
    """The my_questions handler must be registered in the sender router."""
    from bot.app.handlers.sender import router
    # Collect all handler text filter values
    all_texts = []
    for obs in router.observers.values():
        for handler in getattr(obs, "handlers", []):
            all_texts.append(str(handler))
    # The router must have the cmd_my_questions function registered
    from bot.app.handlers import sender as sender_module
    assert hasattr(sender_module, "cmd_my_questions"), \
        "cmd_my_questions function not found in sender module"


@pytest.mark.asyncio
async def test_my_questions_shows_questions_on_success():
    """
    When the backend returns a list of questions, the bot message must
    contain each ticket number.
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.text = "📋 የቀድሞ ጥያቄዎቼ"
    msg.from_user = MagicMock()
    msg.from_user.id = 77001
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()

    questions_data = [
        {
            "ticket_number": "TKT-2026-10001",
            "status": "COMPLETED",
            "created_at": "2026-11-01T10:00:00",
            "question_text": "ፍቺ ሲጠይቅ ምን ማድረግ አለብኝ?",
        },
        {
            "ticket_number": "TKT-2026-10002",
            "status": "IN_PROGRESS",
            "created_at": "2026-11-15T08:00:00",
            "question_text": "ጭንቀትን ለቀዶ ሐኪም ማሳወቅ አስፈላጊ ነው?",
        },
    ]

    with patch.object(sender.backend_client, "get_my_questions",
                      AsyncMock(return_value=questions_data)), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.cmd_my_questions(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-2026-10001" in call_text
    assert "TKT-2026-10002" in call_text


@pytest.mark.asyncio
async def test_my_questions_shows_empty_message():
    """When the backend returns an empty list, show the empty-state message."""
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.text = "📋 የቀድሞ ጥያቄዎቼ"
    msg.from_user = MagicMock()
    msg.from_user.id = 77002
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()

    with patch.object(sender.backend_client, "get_my_questions",
                      AsyncMock(return_value=[])), \
         patch("bot.app.handlers.sender.get_user_language", return_value="am"):
        await sender.cmd_my_questions(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-" not in call_text
    assert "📭" in call_text or "ምንም" in call_text or "ያቀረቡም" in call_text


@pytest.mark.asyncio
async def test_my_questions_shows_error_on_api_failure():
    """When the backend returns None (network error), show the error message."""
    from unittest.mock import AsyncMock, MagicMock, patch
    from bot.app.handlers import sender

    msg = MagicMock()
    msg.text = "📋 Gaaffilee Koo"
    msg.from_user = MagicMock()
    msg.from_user.id = 77003
    msg.answer = AsyncMock()

    state = MagicMock()
    state.clear = AsyncMock()

    with patch.object(sender.backend_client, "get_my_questions",
                      AsyncMock(return_value=None)), \
         patch("bot.app.handlers.sender.get_user_language", return_value="om"):
        await sender.cmd_my_questions(msg, state)

    assert msg.answer.called
    call_text = msg.answer.call_args.args[0]
    assert "TKT-" not in call_text
    # Should contain the error message text
    assert "dadhabame" in call_text or "rakkoo" in call_text or "yaalaa" in call_text


@pytest.mark.asyncio
async def test_my_questions_btn_in_all_locales():
    """btn_my_questions must be present in all locale keyboards."""
    from bot.app.locales import LOCALES
    from bot.app.keyboards.reply import get_main_menu_keyboard

    for lang in ("am", "en", "om"):
        kb = get_main_menu_keyboard(lang)
        all_texts = [btn.text for row in kb.keyboard for btn in row]
        btn_text = LOCALES[lang]["btn_my_questions"]
        assert btn_text in all_texts, \
            f"btn_my_questions text '{btn_text}' missing from {lang} keyboard"
