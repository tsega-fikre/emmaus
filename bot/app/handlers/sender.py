from typing import Any, Optional
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.app.locales import (
    get_text,
    get_strings,
    get_status_label,
    get_user_language,
    set_user_language,
    LOCALES,
)
from bot.app.keyboards.reply import (
    get_main_menu_keyboard,
    get_cancel_keyboard,
    get_language_inline_keyboard,
    get_topics_inline_keyboard,
    get_topic_label,
)
from bot.app.services.backend_client import backend_client

router = Router()

# In-process deduplication guard for concurrent consent-prompt requests.
# Keyed by (telegram_user_id, question_id).  An entry is present only while
# a consent-prompt dispatch is in flight for that pair; it is removed once the
# attempt settles (success or failure).  This prevents two simultaneous
# process_view_answer coroutines from both passing the backend consent-status
# check and sending duplicate inline keyboards.
# The set is intentionally ephemeral (not persisted) so a process restart
# never permanently blocks a legitimate future prompt.
_consent_prompt_in_flight: set = set()


class QuestionForm(StatesGroup):
    waiting_for_topic = State()
    waiting_for_text = State()


class StatusForm(StatesGroup):
    waiting_for_ticket = State()


class AnswerForm(StatesGroup):
    waiting_for_ticket = State()


def get_all_locale_values(key: str) -> list[str]:
    """Helper to match button text across all supported languages."""
    return [loc[key] for loc in LOCALES.values() if key in loc]


# /start handler
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    lang = get_user_language(message.from_user.id)
    cfg = await backend_client.get_public_bot_config()

    if cfg and cfg.get("maintenance_mode"):
        maint_msg = cfg.get("maintenance_message", {}).get(lang) or get_text("welcome", lang)
        await message.answer(maint_msg, parse_mode="HTML")
        return

    welcome_text = (cfg.get("welcome_message", {}).get(lang) if cfg else None) or get_text("welcome", lang)
    await message.answer(
        welcome_text,
        reply_markup=get_main_menu_keyboard(lang),
        parse_mode="HTML",
    )


# /about handler
@router.message(Command("about"))
async def cmd_about(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)
    cfg = await backend_client.get_public_bot_config()
    about_text = (cfg.get("about_text", {}).get(lang) if cfg else None) or get_text("about", lang) if "about" in get_strings(lang) else "ኤማሁስ — የሊቃውንትና ባለሙያዎች መድረክ"
    await message.answer(about_text, parse_mode="HTML")


# /contact handler
@router.message(Command("contact"))
async def cmd_contact(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)
    cfg = await backend_client.get_public_bot_config()
    contact_text = (cfg.get("contact_support_text", {}).get(lang) if cfg else None) or "እባክዎ አስተዳዳሪዎችን ያነጋግሩ፦ @jit_gibi_gubae_admin"
    await message.answer(contact_text, parse_mode="HTML")


# /language & language button handler
@router.message(Command("language"))
@router.message(Command("lang"))
@router.message(F.text.in_(get_all_locale_values("btn_language")))
async def cmd_language(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)
    await message.answer(
        get_text("lang_prompt", lang),
        reply_markup=get_language_inline_keyboard(),
        parse_mode="HTML",
    )


# Language selection callback query handler
@router.callback_query(F.data.startswith("setlang_"))
async def callback_set_language(callback: CallbackQuery):
    lang_code = callback.data.split("_")[1]
    user_id = callback.from_user.id
    set_user_language(user_id, lang_code)
    await callback.answer()
    confirm_text = get_text("lang_selected", lang_code)
    await callback.message.answer(
        confirm_text,
        reply_markup=get_main_menu_keyboard(lang_code),
        parse_mode="HTML",
    )


# /help & button handler
@router.message(Command("help"))
@router.message(F.text.in_(get_all_locale_values("btn_help")))
async def cmd_help(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)
    await message.answer(
        get_text("help", lang),
        reply_markup=get_main_menu_keyboard(lang),
        parse_mode="HTML",
    )


# Cancel handler
@router.message(F.text.in_(get_all_locale_values("btn_cancel")))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    lang = get_user_language(message.from_user.id)
    await message.answer(
        get_text("canceled", lang),
        reply_markup=get_main_menu_keyboard(lang),
    )


_MY_QUESTIONS_PAGE_SIZE = 10


def _build_my_questions_text(questions: list, lang: str, offset: int) -> str:
    """Build the formatted question list text for a page."""
    from bot.app.locales import get_text, get_status_label
    header = get_text("my_questions_header", lang)
    items = []
    for q in questions:
        ticket = q.get("ticket_number", "?")
        raw_status = q.get("status", "NEW")
        status_label = get_status_label(raw_status, lang)
        created = str(q.get("created_at", ""))[:10]
        question_text = q.get("question_text", "")
        preview = (question_text[:60] + "…") if len(question_text) > 60 else question_text
        item_tmpl = get_text("my_questions_item", lang)
        items.append(item_tmpl.format(
            ticket_number=ticket,
            status=status_label,
            created_at=created,
            question_preview=preview,
        ))
    page_num = (offset // _MY_QUESTIONS_PAGE_SIZE) + 1
    page_info = (
        f"\n<i>({get_text('my_questions_page', lang).format(page=page_num)})</i>"
        if "my_questions_page" in get_text("my_questions_page", lang)
        else f"\n<i>(ገጽ {page_num})</i>" if lang == "am"
        else f"\n<i>(Page {page_num})</i>" if lang == "en"
        else f"\n<i>(Fuula {page_num})</i>"
    )
    text = header + "\n".join(items) + page_info
    return text[:4000] + "\n…" if len(text) > 4000 else text


def _build_show_more_keyboard(lang: str, next_offset: int) -> InlineKeyboardMarkup:
    """Build an inline keyboard with a Show More button."""
    if lang == "am":
        btn_text = "📄 ተጨማሪ ጥያቄዎች ይሳዩ"
    elif lang == "en":
        btn_text = "📄 Show More"
    else:
        btn_text = "📄 Dabalata Agarsiisi"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=btn_text, callback_data=f"myq_page:{next_offset}:{lang}")
    ]])


# ==============================================================================
# My Questions Workflow — paginated list of sender's own questions
# ==============================================================================
@router.message(F.text.in_(get_all_locale_values("btn_my_questions")))
async def cmd_my_questions(message: Message, state: FSMContext):
    """
    Display the sender's own questions, 10 per page, with a Show More
    inline button when additional pages exist.
    """
    await state.clear()
    lang = get_user_language(message.from_user.id)

    try:
        # Fetch one extra beyond the page size to detect whether more exist
        questions = await backend_client.get_my_questions(
            telegram_id=message.from_user.id,
            limit=_MY_QUESTIONS_PAGE_SIZE + 1,
            offset=0,
        )
    except Exception:
        questions = None

    if questions is None:
        await message.answer(
            get_text("my_questions_error", lang),
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    if len(questions) == 0:
        await message.answer(
            get_text("my_questions_empty", lang),
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    has_more = len(questions) > _MY_QUESTIONS_PAGE_SIZE
    page_questions = questions[:_MY_QUESTIONS_PAGE_SIZE]

    text = _build_my_questions_text(page_questions, lang, offset=0)
    reply_markup = _build_show_more_keyboard(lang, _MY_QUESTIONS_PAGE_SIZE) if has_more else get_main_menu_keyboard(lang)

    await message.answer(
        text,
        reply_markup=reply_markup,
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("myq_page:"))
async def callback_my_questions_page(callback: CallbackQuery, state: FSMContext):
    """
    Handle Show More button for My Questions pagination.
    Callback data format: myq_page:<offset>:<lang>
    """
    await callback.answer()
    parts = callback.data.split(":", 2)
    if len(parts) != 3:
        return
    try:
        offset = int(parts[1])
    except ValueError:
        return
    lang = parts[2] if parts[2] in ("am", "en", "om") else get_user_language(callback.from_user.id)

    try:
        questions = await backend_client.get_my_questions(
            telegram_id=callback.from_user.id,
            limit=_MY_QUESTIONS_PAGE_SIZE + 1,
            offset=offset,
        )
    except Exception:
        questions = None

    if questions is None:
        await callback.message.reply(
            get_text("my_questions_error", lang),
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    if len(questions) == 0:
        # Edge case: nothing on this page (data changed between pages)
        no_more = (
            "ተጨማሪ ጥያቄዎች አልተገኙም።" if lang == "am"
            else "No more questions found." if lang == "en"
            else "Gaaffii dabalataatu hin argamne."
        )
        await callback.message.reply(
            no_more,
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="HTML",
        )
        return

    has_more = len(questions) > _MY_QUESTIONS_PAGE_SIZE
    page_questions = questions[:_MY_QUESTIONS_PAGE_SIZE]

    text = _build_my_questions_text(page_questions, lang, offset=offset)
    reply_markup = _build_show_more_keyboard(lang, offset + _MY_QUESTIONS_PAGE_SIZE) if has_more else get_main_menu_keyboard(lang)

    await callback.message.reply(
        text,
        reply_markup=reply_markup,
        parse_mode="HTML",
    )


# ==============================================================================
# Question Submission Workflow (User-Friendly Topic Selection)
# ==============================================================================
@router.message(F.text.in_(get_all_locale_values("btn_send_question")))
async def start_question_submission(message: Message, state: FSMContext):
    """
    Step 1: Displays clean, friendly topic selection menu without exposing
    internal department structures or administrative hierarchies.
    """
    lang = get_user_language(message.from_user.id)
    cfg = await backend_client.get_public_bot_config()

    if cfg and cfg.get("maintenance_mode"):
        maint_msg = cfg.get("maintenance_message", {}).get(lang) or get_text("welcome", lang)
        await message.answer(maint_msg, parse_mode="HTML")
        return

    await state.set_state(QuestionForm.waiting_for_topic)
    from bot.app.keyboards.reply import USER_TOPICS
    dept_lines = "\n\n".join(
        f"• <b>{t['label_am']}</b>\n  {t['description']}"
        for t in USER_TOPICS
    )
    prompt_text = f"{get_text('select_topic_prompt', lang)}\n\n{dept_lines}"
    await message.answer(
        prompt_text,
        reply_markup=get_topics_inline_keyboard(lang),
        parse_mode="HTML",
    )


@router.callback_query(QuestionForm.waiting_for_topic, F.data.startswith("topic_"))
async def process_topic_selection(callback: CallbackQuery, state: FSMContext):
    """
    Step 2: Saves the chosen user-facing topic hint, prompts for the question
    in text or voice, and presents a cancel/back keyboard.
    """
    topic_code = callback.data.replace("topic_", "", 1)
    lang = get_user_language(callback.from_user.id)
    topic_label = get_topic_label(topic_code, lang)

    await state.update_data(selected_topic=topic_code, topic_label=topic_label)
    await state.set_state(QuestionForm.waiting_for_text)
    await callback.answer()

    prompt = get_text("topic_selected_prompt", lang).format(topic=topic_label)
    await callback.message.answer(
        prompt,
        reply_markup=get_cancel_keyboard(lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "back_to_main")
async def callback_back_to_main(callback: CallbackQuery, state: FSMContext):
    """
    Navigation: Returns the user to the main menu without creating a ticket.
    """
    await state.clear()
    lang = get_user_language(callback.from_user.id)
    await callback.answer()
    await callback.message.answer(
        get_text("welcome", lang),
        reply_markup=get_main_menu_keyboard(lang),
        parse_mode="HTML",
    )


@router.message(QuestionForm.waiting_for_text, F.text)
async def process_question_text(message: Message, state: FSMContext, event_update: Optional[Any] = None):
    lang = get_user_language(message.from_user.id)

    # Allow cancellation at text entry step
    if message.text in get_all_locale_values("btn_cancel"):
        await state.clear()
        await message.answer(get_text("canceled", lang), reply_markup=get_main_menu_keyboard(lang))
        return

    question_text = message.text.strip()
    if len(question_text) < 5:
        short_prompt = (
            "እባክዎ ጥያቄዎን በበቂ ሁኔታ ዘርዘር አድርገው ይጻፉ።" if lang == "am"
            else "Please provide a more detailed question." if lang == "en"
            else "Mee gaaffii keessan bal'inaan barreessaa."
        )
        await message.answer(short_prompt)
        return

    data = await state.get_data()
    topic_code = data.get("selected_topic")
    if topic_code not in {"faith", "psychology", "life"}:
        await state.set_state(QuestionForm.waiting_for_topic)
        await message.answer(
            get_text("select_topic_prompt", lang),
            reply_markup=get_topics_inline_keyboard(lang),
            parse_mode="HTML",
        )
        return
    topic_label = data.get("topic_label") or get_topic_label(topic_code, lang)

    try:
        result = await backend_client.submit_question(
            telegram_id=message.from_user.id,
            sender_name=message.from_user.full_name,
            question_text=question_text,
            question_type="TEXT",
            topic_hint=topic_label,
            telegram_update_id=getattr(event_update, "update_id", None),
        )
    except Exception:
        result = None

    await state.clear()

    if result and result.get("success"):
        q_data = result["data"]
        ticket_number = q_data["ticket_number"]
        status_text = get_status_label(q_data.get("status", "NEW"), lang)
        response_msg = get_text("question_received", lang).format(
            ticket_number=ticket_number,
            topic=topic_label,
            status=status_text,
        )
        await message.answer(response_msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")
    else:
        # Backend did not confirm persistence — never fabricate a ticket number
        error_msg = get_text("question_error", lang)
        await message.answer(error_msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")


@router.message(QuestionForm.waiting_for_text, F.voice)
async def process_question_voice(message: Message, state: FSMContext, event_update: Optional[Any] = None):
    lang = get_user_language(message.from_user.id)
    data = await state.get_data()
    topic_code = data.get("selected_topic")
    if topic_code not in {"faith", "psychology", "life"}:
        await state.set_state(QuestionForm.waiting_for_topic)
        await message.answer(
            get_text("select_topic_prompt", lang),
            reply_markup=get_topics_inline_keyboard(lang),
            parse_mode="HTML",
        )
        return
    topic_label = data.get("topic_label") or get_topic_label(topic_code, lang)
    voice_desc = "የድምፅ ጥያቄ" if lang == "am" else "Voice Question" if lang == "en" else "Gaaffii Sagalee"

    try:
        result = await backend_client.submit_question(
            telegram_id=message.from_user.id,
            sender_name=message.from_user.full_name,
            question_text=f"[{voice_desc} - {topic_label}]",
            question_type="VOICE",
            attachment_ref=message.voice.file_id,
            topic_hint=topic_label,
            telegram_update_id=getattr(event_update, "update_id", None),
        )
    except Exception:
        result = None

    await state.clear()

    if result and result.get("success"):
        q_data = result["data"]
        ticket_number = q_data["ticket_number"]
        status_text = get_status_label(q_data.get("status", "NEW"), lang)
        response_msg = get_text("question_received", lang).format(
            ticket_number=ticket_number,
            topic=topic_label,
            status=status_text,
        )
        await message.answer(response_msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")
    else:
        # Backend did not confirm persistence — never fabricate a ticket number
        error_msg = get_text("question_error", lang)
        await message.answer(error_msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")


# ==============================================================================
# Question Status Check Workflow
# ==============================================================================
@router.message(F.text.in_(get_all_locale_values("btn_check_status")))
async def start_check_status(message: Message, state: FSMContext):
    await state.set_state(StatusForm.waiting_for_ticket)
    lang = get_user_language(message.from_user.id)
    await message.answer(
        get_text("prompt_ticket_number", lang),
        reply_markup=get_cancel_keyboard(lang),
        parse_mode="HTML",
    )


@router.message(StatusForm.waiting_for_ticket, F.text)
async def process_check_status(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)

    if message.text in get_all_locale_values("btn_cancel"):
        await state.clear()
        await message.answer(get_text("canceled", lang), reply_markup=get_main_menu_keyboard(lang))
        return

    ticket_num = message.text.strip().upper()
    try:
        q_data = await backend_client.get_question_by_ticket(ticket_num, telegram_id=message.from_user.id)
    except Exception:
        q_data = None

    await state.clear()
    if q_data:
        topic_display = q_data.get("primary_department_name") or q_data.get("approved_specialization_name") or "—"
        report = get_text("status_report", lang).format(
            ticket_number=q_data["ticket_number"],
            topic=topic_display,
            status=get_status_label(q_data.get("status", "NEW"), lang),
            created_at=str(q_data.get("created_at", ""))[:16],
            question_text=q_data.get("question_text", ""),
        )
        await message.answer(report, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")
    else:
        await message.answer(get_text("ticket_not_found", lang), reply_markup=get_main_menu_keyboard(lang))


# ==============================================================================
# Answer Viewing Workflow
# ==============================================================================
@router.message(F.text.in_(get_all_locale_values("btn_view_answer")))
async def start_view_answer(message: Message, state: FSMContext):
    await state.set_state(AnswerForm.waiting_for_ticket)
    lang = get_user_language(message.from_user.id)
    await message.answer(
        get_text("prompt_ticket_number", lang),
        reply_markup=get_cancel_keyboard(lang),
        parse_mode="HTML",
    )


@router.message(AnswerForm.waiting_for_ticket, F.text)
async def process_view_answer(message: Message, state: FSMContext):
    lang = get_user_language(message.from_user.id)

    if message.text in get_all_locale_values("btn_cancel"):
        await state.clear()
        await message.answer(get_text("canceled", lang), reply_markup=get_main_menu_keyboard(lang))
        return

    ticket_num = message.text.strip().upper()
    try:
        q_data = await backend_client.get_question_by_ticket(ticket_num, telegram_id=message.from_user.id)
    except Exception:
        q_data = None

    await state.clear()
    if not q_data:
        await message.answer(get_text("ticket_not_found", lang), reply_markup=get_main_menu_keyboard(lang))
        return

    answer_obj = q_data.get("current_answer")
    if answer_obj and answer_obj.get("answer_status") in ["APPROVED", "SENT"]:
        msg = get_text("answer_ready_header", lang).format(
            ticket_number=ticket_num,
            sent_at=str(answer_obj.get("sent_at", ""))[:16] or ("ዛሬ" if lang == "am" else "Today" if lang == "en" else "Har'a"),
            answer_text=answer_obj.get("answer_text", ""),
        )
        await message.answer(msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")

        # Send consent prompt only when delivery is confirmed (delivery_status == "DELIVERED").
        # Rules enforced here:
        #   1. Prompt follows confirmed delivery — not mere approval.
        #   2. Answer is already shown above; consent outcome cannot un-send it.
        #   3. No prompt on failed or uncertain delivery.
        #   4. If the consent-status API fails, times out, or returns an unexpected
        #      response, do NOT send a prompt — unknown state is treated as
        #      "may already have a record", not as "safe to send".
        #   5. In-process deduplication key prevents two concurrent coroutines
        #      for the same sender+question from both sending a prompt.
        delivery_status = answer_obj.get("delivery_status")
        if delivery_status == "DELIVERED":
            question_id = q_data.get("id")
            if question_id:
                dedup_key = (message.from_user.id, question_id)

                # --- Fix 2: concurrent-request guard ---
                # If another coroutine for this (user, question) pair is already
                # in flight, skip — it will send the prompt if appropriate.
                if dedup_key in _consent_prompt_in_flight:
                    return
                _consent_prompt_in_flight.add(dedup_key)

                try:
                    # --- Fix 1: treat any API failure as "unknown — do not send" ---
                    # Only send the prompt when the API explicitly confirms no prior
                    # record (has_any_record is False).  None, exceptions, and any
                    # response where has_any_record is True all suppress the prompt.
                    try:
                        consent_status = await backend_client.get_consent_status(
                            telegram_id=message.from_user.id,
                            question_id=question_id,
                        )
                    except Exception:
                        consent_status = None  # API failure → treat as unknown → no prompt

                    confirmed_no_record = (
                        consent_status is not None
                        and consent_status.get("has_any_record") is False
                    )

                    if confirmed_no_record:
                        from bot.app.handlers.consent import send_consent_prompt
                        try:
                            await send_consent_prompt(
                                bot=message.bot,
                                telegram_chat_id=message.from_user.id,
                                question_id=question_id,
                                lang=lang,
                            )
                        except Exception:
                            # Prompt failure is swallowed — answer was already delivered.
                            pass
                finally:
                    _consent_prompt_in_flight.discard(dedup_key)
    else:
        await message.answer(
            get_text("answer_not_ready", lang).format(ticket_number=ticket_num),
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="HTML",
        )
