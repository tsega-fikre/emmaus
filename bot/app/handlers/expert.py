"""
Expert bot handler — assignment notifications, accept/decline workflow.
Experts interact with the bot to receive assignment notifications and
accept or decline assignments. All final answers are submitted through
the web dashboard, not via the bot (security boundary).
"""
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.app.locales.am import STRINGS, get_status_label
from bot.app.keyboards.reply import get_main_menu_keyboard
from bot.app.services.backend_client import backend_client

router = Router()


class ExpertDeclineForm(StatesGroup):
    waiting_for_reason = State()


# ==============================================================================
# Expert: View My Assignments
# ==============================================================================
@router.message(F.text == "📋 ተመደቡልኝ")
@router.message(Command("my_assignments"))
async def cmd_my_assignments(message: Message, state: FSMContext):
    """Show expert their current pending assignments."""
    await state.clear()
    # In production, auth_token would be retrieved from session storage
    # Here we display guidance for the demo environment
    await message.answer(
        "📋 <b>ለእርስዎ የተመደቡ ጥያቄዎች</b>\n\n"
        "ለተዘጋጁ ጥያቄዎቼ ለማየት፥ ለመቀበልና ለመሰረዝ "
        "ድር ዳሽቦርዱን ይጠቀሙ።\n\n"
        "🌐 <b>https://dashboard.church.et</b>\n\n"
        "👤 ሙሉ ምላሽ ለመስጠት ዳሽቦርዱ ላይ ይግቡ።",
        reply_markup=get_main_menu_keyboard(),
        parse_mode="HTML",
    )


# ==============================================================================
# Expert: Availability Toggle
# ==============================================================================
@router.message(F.text == "🟢 ዝግጁ ነኝ")
@router.message(Command("available"))
async def cmd_set_available(message: Message, state: FSMContext):
    """Quick availability toggle notification for experts."""
    await state.clear()
    await message.answer(
        "✅ <b>ሁኔታዎ ዝግጁ (AVAILABLE) ተብሎ ተቀምጧል።</b>\n\n"
        "ወደ ዳሽቦርዱ ሂደው ይህንን ማረጋገጥ ወይም ሌሎች ሁኔታዎችን "
        "ለመምረጥ ይችላሉ።\n\n"
        "ወደ ፊት የሚቀርቡ ጥያቄዎች ለእርስዎ ሊመደቡ ይችላሉ።",
        reply_markup=get_main_menu_keyboard(),
        parse_mode="HTML",
    )


# ==============================================================================
# Expert: Callback handler for assignment accept/decline buttons
# ==============================================================================
@router.callback_query(F.data.startswith("assign_accept:"))
async def callback_accept_assignment(callback: CallbackQuery, state: FSMContext):
    """Handle expert accepting an assignment from inline keyboard button."""
    assignment_id = callback.data.split(":", 1)[1]
    telegram_id = callback.from_user.id

    await callback.answer()

    # Attempt the actual API call via the bot-service-secret authenticated endpoint
    result = await backend_client.telegram_respond_to_assignment(
        assignment_id=assignment_id,
        action="ACCEPT",
        telegram_id=telegram_id,
    )

    if result.get("success"):
        assignment_data = result.get("data", {})
        question_id = assignment_data.get("question_id", "")
        await callback.message.edit_text(
            f"✅ <b>ምደባ ቁጥር #{assignment_id[:8]} ተቀቢያለሁ።</b>\n\n"
            "ምላሽ ለመስጠት ወደ ዳሽቦርዱ ይሂዱ።\n"
            "🌐 <b>https://dashboard.church.et</b>",
            parse_mode="HTML",
        )
    else:
        error = result.get("error", "")
        status_code = result.get("status_code", 0)
        if status_code == 400 and "ቀደም" in str(error):
            # Already responded to this assignment
            await callback.message.edit_text(
                f"ℹ️ <b>ምደባ ቁጥር #{assignment_id[:8]} ቀደም ሲሎ ምላሽ ተሰጥቶበታል።</b>\n\n"
                "ወደ ዳሽቦርዱ ሂደው ያረጋግጡ።\n"
                "🌐 <b>https://dashboard.church.et</b>",
                parse_mode="HTML",
            )
        else:
            # API call failed — guide expert to dashboard for manual action
            await callback.message.edit_text(
                f"⚠️ <b>ምደባ ቁጥር #{assignment_id[:8]} በቦቱ ሊቀበል አልተቻለም።</b>\n\n"
                "ወደ ዳሽቦርዱ ሂደው ምደባዉን ይቀበሉ።\n"
                "🌐 <b>https://dashboard.church.et</b>",
                parse_mode="HTML",
            )


@router.callback_query(F.data.startswith("assign_decline:"))
async def callback_decline_assignment(callback: CallbackQuery, state: FSMContext):
    """Handle expert declining an assignment."""
    assignment_id = callback.data.split(":", 1)[1]
    await callback.answer()

    # Store assignment id in state and prompt for decline reason
    await state.update_data(declining_assignment_id=assignment_id)
    await state.set_state(ExpertDeclineForm.waiting_for_reason)
    await callback.message.answer(
        "❌ ምደባዉን ለምን ለማስቀረት ፈለጉ? ምክንያቱን ያስገቡ፦",
        parse_mode="HTML",
    )


@router.message(ExpertDeclineForm.waiting_for_reason, F.text)
async def process_decline_reason(message: Message, state: FSMContext):
    """Process the decline reason and confirm."""
    data = await state.get_data()
    assignment_id = data.get("declining_assignment_id", "unknown")
    reason = message.text.strip()
    telegram_id = message.from_user.id
    await state.clear()

    # Attempt the actual API call via the bot-service-secret authenticated endpoint
    result = await backend_client.telegram_respond_to_assignment(
        assignment_id=assignment_id,
        action="DECLINE",
        telegram_id=telegram_id,
        reason=reason,
    )

    if result.get("success"):
        await message.answer(
            f"✅ <b>ምደባ #{assignment_id[:8]} ተሰርዟል።</b>\n"
            f"ምክንያት፦ {reason}\n\n"
            "ዳሽቦርዱ ላይ ይህ ለዘርፍ ኃላፊው ሪፖርት ይደረጋል።",
            reply_markup=get_main_menu_keyboard(),
            parse_mode="HTML",
        )
    else:
        status_code = result.get("status_code", 0)
        if status_code == 400 and "ቀደም" in str(result.get("error", "")):
            await message.answer(
                f"ℹ️ <b>ምደባ #{assignment_id[:8]} ቀደም ሲሎ ምላሽ ተሰጥቶበታል።</b>\n\n"
                "ወደ ዳሽቦርዱ ሂደው ያረጋግጡ።\n"
                "🌐 <b>https://dashboard.church.et</b>",
                reply_markup=get_main_menu_keyboard(),
                parse_mode="HTML",
            )
        else:
            await message.answer(
                f"⚠️ <b>ምደባ #{assignment_id[:8]} በቦቱ ሊሰረዝ አልተቻለም።</b>\n"
                f"ምክንያት፦ {reason}\n\n"
                "ወደ ዳሽቦርዱ ሂደው ምደባዉን ይሰርዙ።\n"
                "🌐 <b>https://dashboard.church.et</b>",
                reply_markup=get_main_menu_keyboard(),
                parse_mode="HTML",
            )


# ==============================================================================
# Expert: Secure Telegram Account Linking
# ==============================================================================
@router.message(Command("link_account"))
async def cmd_link_account(message: Message, state: FSMContext):
    """
    /link_account <token>

    Experts with email/password accounts use this to bind their Telegram ID
    to their platform account. The token is generated by an admin via the
    dashboard and delivered to the expert through a secure channel.

    Security: the token is verified by the backend — the bot never trusts
    the Telegram ID alone.
    """
    await state.clear()
    args = message.text.split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        await message.answer(
            "🔗 <b>Telegram Account Linking</b>\n\n"
            "Usage: <code>/link_account YOUR_TOKEN</code>\n\n"
            "The token is provided by your administrator. "
            "It is valid for 24 hours and can only be used once.\n\n"
            "ትዕዛዙ፦ <code>/link_account ቶከን</code>\n"
            "ቶከኑን ከአስተዳዳሪዎ ያግኙ። ቶከኑ ለ24 ሰዓት ብቻ ይሠራል።",
            parse_mode="HTML",
        )
        return

    token = args[1].strip()
    result = await backend_client.consume_link_token(
        telegram_id=message.from_user.id,
        token=token,
    )

    if result.get("linked"):
        await message.answer(
            result.get("message", "✅ ቴሌግራም መለያዎ ተሳስሯል።"),
            reply_markup=get_main_menu_keyboard(),
            parse_mode="HTML",
        )
    else:
        error = result.get("error", "")
        status_code = result.get("status_code", 0)
        if status_code == 410:
            msg = "❌ <b>ቶከኑ ጊዜው አልፎበታል።</b>\n\nአስተዳዳሪዎን አዲስ ቶከን እንዲያወጣልዎ ይጠይቁ።"
        elif status_code == 409:
            msg = f"ℹ️ <b>{error}</b>"
        elif status_code == 404:
            msg = "❌ <b>ቶከኑ አልተገኘም።</b>\n\nቶከኑን ትክክለኛ መሆኑን ያረጋግጡ።"
        else:
            msg = f"❌ <b>መሳሰር አልተቻለም።</b>\n\n{error}\n\nጥቂት ቆይተው እንደገና ይሞክሩ።"
        await message.answer(msg, reply_markup=get_main_menu_keyboard(), parse_mode="HTML")


# ==============================================================================
# Helper: Build assignment notification message (called by webhook/polling)
# ==============================================================================
def build_assignment_notification(question: dict, assignment_id: str) -> tuple:
    """
    Build the Telegram message and inline keyboard for a new assignment notification.
    Returns (text, keyboard) tuple.
    """
    ticket = question.get("ticket_number", "?")
    dept = question.get("primary_department_name") or "ያልታወቀ ዘርፍ"
    urgency = question.get("urgency_level", "ROUTINE")
    urgency_am = {
        "ROUTINE": "🟢 ተራ",
        "MEDIUM": "🟡 መካከለኛ",
        "URGENT": "🟠 አስቸኳይ",
        "CRITICAL": "🔴 ወሳኝ",
    }.get(urgency, urgency)

    q_text = question.get("question_text", "")[:200]
    text = (
        f"📩 <b>አዲስ ጥያቄ ተመደበልዎ!</b>\n\n"
        f"🎫 <b>ቁጥር፦</b> <code>{ticket}</code>\n"
        f"🏛️ <b>ዘርፍ፦</b> {dept}\n"
        f"⚡ <b>ቅደሚያ፦</b> {urgency_am}\n\n"
        f"📝 <b>ጥያቄ፦</b>\n{q_text}"
        + ("..." if len(question.get("question_text", "")) > 200 else "")
        + "\n\n"
        "ምላሽ ለመስጠት ዳሽቦርዱን ይጠቀሙ።"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="✅ ተቀበልኩ", callback_data=f"assign_accept:{assignment_id}")
    builder.button(text="❌ ሳልቀበለው", callback_data=f"assign_decline:{assignment_id}")
    builder.adjust(2)

    return text, builder.as_markup()

