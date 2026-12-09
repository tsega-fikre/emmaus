"""
Bot handler — Telegram sender publication consent.

Triggered in two ways:
1. Automatically: when the sender views their APPROVED answer, they are offered an inline
   consent prompt via keyboard buttons (consent_grant:<qid> / consent_decline:<qid>).
2. Manually: /withdraw_consent <TICKET_NUMBER> command for senders who want to revoke.

Design principles:
- Only the question's original sender can respond to their own consent prompt.
- Consent decision is recorded in the backend consent_records table via the
  X-Bot-Service-Secret authenticated POST /consent/telegram endpoint.
- Telegram IDs are NEVER forwarded to any dashboard endpoint.
- Withdrawal appends a new record; it does NOT erase the original grant.
- Consent text version is controlled server-side and displayed verbatim to the sender.
"""
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from bot.app.locales import get_text, get_user_language
from bot.app.keyboards.reply import get_main_menu_keyboard
from bot.app.services.backend_client import backend_client

router = Router()

# ---------------------------------------------------------------------------
# Consent inline keyboard builder
# ---------------------------------------------------------------------------

CONSENT_TEXT_AM = (
    "📢 <b>ፈቃድ ጥያቄ — ለሕዝብ ቻናል ህትመት</b>\n\n"
    "ጥያቄዎ እና ለጥያቄዎ የተሰጠው ምላሽ፣ <b>ስምዎ እና ማንኛውም የግል መረጃዎ ሳይጠቀስ</b>፣ "
    "ሙሉ በሙሉ ስምን አስቀርቶ ለሕዝብ ቴሌግራም ቻናላችን ሊታተም ይፈቅዳሉ?\n\n"
    "✅ <b>ፈቃድ ሰጠሁ</b> — ጥያቄዬ ስምን አስቀርቶ ሊታተም ይፈቀዳል።\n"
    "❌ <b>አልፈቅድም</b> — ጥያቄዬ ሊታተም አይፈቀድም።\n\n"
    "<i>ፈቃድ ከሰጡ በኋላ፣ ህትመቱ ከመፈጸሙ አስቀድሞ ሊሰርዙ ይችላሉ።</i>"
)

CONSENT_TEXT_EN = (
    "📢 <b>Consent Request — Public Channel Publication</b>\n\n"
    "Do you permit your question and expert answer to be published <b>anonymously</b> "
    "on our public Telegram channel (no names or personal details disclosed)?\n\n"
    "✅ <b>Grant Consent</b> — my question may be published anonymously.\n"
    "❌ <b>Decline</b> — my question must not be published.\n\n"
    "<i>You may withdraw consent at any time before the message is published.</i>"
)

CONSENT_TEXT_OM = (
    "📢 <b>Hayyama Gaafachuu — Maxxansa Daandii Ummataa</b>\n\n"
    "Gaaffii fi deebii ogessaa keessan, <b>maqaa fi odeeffannoo dhuunfaa keessan osoo hin ibsin</b>, "
    "karaa daandii Telegram ummataa keenyaatti maxxanfamuuf hayyamtu?\n\n"
    "✅ <b>Hayyama Kenna</b> — gaaffiin koo maqaa osoo hin ibsin maxxanfamuu ni danda'a.\n"
    "❌ <b>Hayyama Hin Kennu</b> — gaaffiin koo maxxanfamuu hin qabu.\n\n"
    "<i>Maxxansi osoo hin raawwatin dura yeroo kamiyyuu hayyama deebisuu dandeessu.</i>"
)


def get_consent_text(lang: str) -> str:
    if lang == "en":
        return CONSENT_TEXT_EN
    elif lang == "om":
        return CONSENT_TEXT_OM
    return CONSENT_TEXT_AM


def build_consent_keyboard(question_id: str, lang: str) -> InlineKeyboardMarkup:
    if lang == "en":
        grant_label = "✅ Grant Consent"
        decline_label = "❌ Decline"
    elif lang == "om":
        grant_label = "✅ Hayyama Kenna"
        decline_label = "❌ Hayyama Hin Kennu"
    else:
        grant_label = "✅ ፈቃድ ሰጠሁ"
        decline_label = "❌ አልፈቅድም"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=grant_label,
                    callback_data=f"consent_grant:{question_id}",
                ),
                InlineKeyboardButton(
                    text=decline_label,
                    callback_data=f"consent_decline:{question_id}",
                ),
            ]
        ]
    )


# ---------------------------------------------------------------------------
# Public helper: send the consent prompt to a sender
# Call this from sender.py after the answer is shown to the user.
# ---------------------------------------------------------------------------
async def send_consent_prompt(
    bot,  # aiogram Bot instance
    telegram_chat_id: int,
    question_id: str,
    lang: str = "am",
):
    """
    Send the publication consent inline keyboard to the sender.
    Called externally (e.g., from answer view handler in sender.py).
    """
    text = get_consent_text(lang)
    keyboard = build_consent_keyboard(question_id, lang)
    await bot.send_message(
        chat_id=telegram_chat_id,
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
    )


# ---------------------------------------------------------------------------
# Callback: consent_grant:<question_id>
# ---------------------------------------------------------------------------
@router.callback_query(F.data.startswith("consent_grant:"))
async def callback_consent_grant(callback: CallbackQuery):
    lang = get_user_language(callback.from_user.id)
    question_id = callback.data.split(":", 1)[1].strip()

    result = await backend_client.record_consent(
        telegram_id=callback.from_user.id,
        question_id=question_id,
        consent_given=True,
        language=lang,
    )

    await callback.answer()

    if result.get("success"):
        if result.get("idempotent"):
            msg = (
                "✅ ቀደም ሲሎ ፈቃድ ሰጥተዋል። ምንም ለውጥ አልተደረገም።"
                if lang == "am"
                else "✅ You have already granted consent. No change made."
                if lang == "en"
                else "✅ Hayyama duraanis kenniteera. Jijjiirama hin jiru."
            )
        else:
            msg = (
                "✅ <b>ፈቃድዎ ተመዝግቧል።</b>\n\nጥያቄዎ ወደ ሕዝብ ቻናሉ ከመወሰዱ አስቀድሞ ሊሰርዙ ይችላሉ።\n"
                "ለመሰረዝ <code>/withdraw_consent</code> እና የጥያቄ ቁጥርዎን ይጠቀሙ።"
                if lang == "am"
                else "✅ <b>Your consent has been recorded.</b>\n\nYou may withdraw before publication using /withdraw_consent."
                if lang == "en"
                else "✅ <b>Hayyamni keessan galma'e.</b>\n\nMaxxansi duratti /withdraw_consent fayyadamuun deebisuu dandeessu."
            )
    else:
        error = result.get("error", "")
        msg = (
            f"❌ <b>ፈቃዱን ለማስቀመጥ አልተሳካም።</b>\n\n{error}\n\nጥቂት ቆይተው እንደገና ይሞክሩ።"
            if lang == "am"
            else f"❌ <b>Failed to record consent.</b>\n\n{error}\n\nPlease try again shortly."
            if lang == "en"
            else f"❌ <b>Hayyama galmeessuu dadhabame.</b>\n\n{error}"
        )

    await callback.message.edit_text(msg, parse_mode="HTML")


# ---------------------------------------------------------------------------
# Callback: consent_decline:<question_id>
# ---------------------------------------------------------------------------
@router.callback_query(F.data.startswith("consent_decline:"))
async def callback_consent_decline(callback: CallbackQuery):
    lang = get_user_language(callback.from_user.id)
    question_id = callback.data.split(":", 1)[1].strip()

    result = await backend_client.record_consent(
        telegram_id=callback.from_user.id,
        question_id=question_id,
        consent_given=False,
        language=lang,
    )

    await callback.answer()

    if result.get("success"):
        msg = (
            "✅ <b>ምርጫዎ ተመዝግቧል — ጥያቄዎ ሊታተም አይፈቀድም።</b>"
            if lang == "am"
            else "✅ <b>Your decision has been recorded — your question will not be published.</b>"
            if lang == "en"
            else "✅ <b>Murteen keessan galma'e — gaaffiin keessan hin maxxanfamu.</b>"
        )
    else:
        error = result.get("error", "")
        msg = (
            f"❌ <b>ምርጫዎን ማስቀመጥ አልተሳካም።</b>\n\n{error}"
            if lang == "am"
            else f"❌ <b>Failed to record your decision.</b>\n\n{error}"
            if lang == "en"
            else f"❌ <b>Murte keessan galmeessuu dadhabame.</b>\n\n{error}"
        )

    await callback.message.edit_text(msg, parse_mode="HTML")


# ---------------------------------------------------------------------------
# Command: /withdraw_consent <TICKET_NUMBER>
# ---------------------------------------------------------------------------
@router.message(Command("withdraw_consent"))
async def cmd_withdraw_consent(message: Message):
    lang = get_user_language(message.from_user.id)
    args = message.text.split(maxsplit=1)

    if len(args) < 2 or not args[1].strip():
        prompt = (
            "ለመሰረዝ፦ <code>/withdraw_consent TKT-2026-XXXXX</code> ብለው ይላኩ።"
            if lang == "am"
            else "Usage: <code>/withdraw_consent TKT-2026-XXXXX</code>"
            if lang == "en"
            else "Fayyadama: <code>/withdraw_consent TKT-2026-XXXXX</code>"
        )
        await message.answer(prompt, parse_mode="HTML")
        return

    ticket_number = args[1].strip().upper()

    # Resolve question_id from ticket number via backend
    q_data = await backend_client.get_question_by_ticket(
        ticket_number, telegram_id=message.from_user.id
    )
    if not q_data:
        not_found = (
            "ጥያቄው አልተገኘም። የጥያቄ ቁጥሩን ያረጋግጡ።"
            if lang == "am"
            else "Ticket not found. Please check the ticket number."
            if lang == "en"
            else "Tikeetni hin argamne. Lakkoofsa tikeetaa mirkaneessaa."
        )
        await message.answer(not_found)
        return

    question_id = q_data.get("id")
    if not question_id:
        await message.answer("ጥያቄ ID ማግኘት አልተቻለም።" if lang == "am" else "Could not resolve question ID.")
        return

    result = await backend_client.withdraw_consent(
        telegram_id=message.from_user.id,
        question_id=question_id,
        reason="Sender requested withdrawal via bot command",
    )

    if result.get("success"):
        msg = (
            "✅ <b>ፈቃድዎ ተሰርዟል።</b>\n\nጥያቄዎ ወደ ሕዝብ ቻናሉ አይወሰድም።"
            if lang == "am"
            else "✅ <b>Your consent has been withdrawn.</b>\n\nYour question will not be published."
            if lang == "en"
            else "✅ <b>Hayyamni keessan haqame.</b>\n\nGaaffiin keessan hin maxxanfamu."
        )
    else:
        error = result.get("error", "")
        msg = (
            f"❌ <b>ፈቃዱን ለመሰርዝ አልተሳካም።</b>\n\n{error}"
            if lang == "am"
            else f"❌ <b>Failed to withdraw consent.</b>\n\n{error}"
            if lang == "en"
            else f"❌ <b>Hayyama haquun dadhabame.</b>\n\n{error}"
        )

    await message.answer(msg, reply_markup=get_main_menu_keyboard(lang), parse_mode="HTML")
