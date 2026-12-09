"""
Afaan Oromoo localization resource catalog for the Telegram Bot.
"""

STRINGS = {
    # General & Greetings
    "welcome": (
        "✝️ <b>Baga nagaan gara tajaajila gaaffii fi deebii hayyootaatti dhuftan!</b>\n\n"
        "Wl-dhaanni kun hayyoota beekamtii qabanii fi ogeeyyii qofaadhaan deebiin kan irratti kennamuudha.\n\n"
        "Tajaajila barbaaddan filannoowwan armaan gadii irraa filadhaa:"
    ),
    "help": (
        "<b>📖 Qajeelfama Itti Fayyadamaa:</b>\n\n"
        "1. <b>Gaaffii Erguu:</b> Ergaa barreeffamaa ykn sagalee ergaa; lakkoofsa eeyyamaa (ticket) ni argattu.\n"
        "2. <b>Haala Gaaffii Ilaaluu:</b> Lakkoofsa gaaffii keessanii galchuun sadarkaa gaaffiin keessan irra jiru hordofaa.\n"
        "3. <b>Deebii Ilaaluu:</b> Deebii ogeessaan qophaa'ee mirkanaa'e dhuunfaan ilaalaa.\n\n"
        "<i>Hubachiisa: Deebiin hundi ogeeyyii namaatiin qofa kennama.</i>"
    ),
    # Menu Buttons
    "btn_send_question": "✍️ Gaaffii Erguu",
    "btn_check_status": "🔍 Haala Gaaffii Ilaaluu",
    "btn_view_answer": "📬 Deebii Ilaaluu",
    "btn_my_questions": "📋 Gaaffilee Koo",
    "btn_language": "🌐 Afaan / Language",
    "btn_help": "ℹ️ Gargaarsa",
    "btn_cancel": "❌ Dhiisi",
    "lang_prompt": "🌐 <b>Mee afaan filattan filadhaa / Please choose your language:</b>",
    "lang_selected": "✅ <b>Afaan keessan milkaa'inaan gara Afaan Oromootti jijjiirameera.</b>",
    "canceled": "Tarkaanfiin dhiifameera.",

    # Question Submission Flow
    "select_topic_prompt": "Gaaffii akkamii qabdu? Mee mata-duree armaan gadii keessaa filadhaa:",
    "topic_selected_prompt": (
        "Mata-duree: <b>{topic}</b>\n\n"
        "✍️ <b>Maaloo gaaffii keessan barreeffamaan ykn sagaleedhaan ergaa.</b>\n\n"
        "<i>Gaaffiin keessan icciitiin eegamee ogeeyyii waldaa ga'umsa qabaniif ni darba.</i>"
    ),
    "btn_back_to_main": "⬅️ Gara Baafata Duraatti",
    "ask_question_prompt": (
        "✍️ <b>Maaloo gaaffii keessan barreeffamaan ykn sagaleedhaan ifatti ergaa.</b>\n\n"
        "Gaaffiin keessan icciitiin eegamee ogeeyyii ga'umsa qabaniif ni darba."
    ),
    "question_received": (
        "✅ <b>Gaaffiin keessan milkaa'inaan qaqqabeera!</b>\n\n"
        "🎫 <b>Lakkoofsa Gaaffii:</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>Mata-duree:</b> {topic}\n"
        "📊 <b>Haala Ammaa:</b> {status}\n\n"
        "<i>Maaloo lakkoofsa kana qabadhaa; yeroo deebiin qophaa'u kanaan argachuu dandeessu.</i>"
    ),
    "question_error": "Dhiifama; gaaffii keessan galmeessuu irratti rakkoon uumameera. Maaloo xiqqoo turanii irra deebiin yaalaa.",

    # My Questions Flow
    "my_questions_header": "📋 <b>Gaaffilee Koo Dhiyeenya:</b>\n\n",
    "my_questions_empty": "📭 <b>Hanga yoonaa gaaffii hin erginne.</b>\n\nGaaffii erguu, <b>✍️ Gaaffii Erguu</b> filadhaa.",
    "my_questions_item": "🎫 <code>{ticket_number}</code> — {status} | {created_at}\n📝 {question_preview}\n",
    "my_questions_error": "Gaaffilee kee fiduu hin dandeenye. Maaloo xiqqoo turanii irra deebiin yaalaa.",
    "my_questions_more": "\n<i>(Gaaffilee {total} argaman; dhiyeenya 10 qofa mul'ifame.)</i>",

    # Status Check Flow
    "prompt_ticket_number": "Maaloo lakkoofsa gaaffii haala isaa baruu barbaaddanii (fkn፦ <code>TKT-2026-12345</code>) galchaa:",
    "ticket_not_found": "Dhiifama; lakkoofsi gaaffii galchitan hin argamne. Maaloo lakkoofsicha sirritti mirkaneeffadhaa.",
    "status_report": (
        "📋 <b>Oodeeffannoo Gaaffii:</b>\n\n"
        "🎫 <b>Lakkoofsa:</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>Mata-duree:</b> {topic}\n"
        "📌 <b>Haala:</b> {status}\n"
        "📅 <b>Guyyaa Ergame:</b> {created_at}\n\n"
        "📝 <b>Gaaffii Dhiyaate:</b>\n<i>{question_text}</i>"
    ),

    # Answer View Flow
    "answer_ready_header": (
        "📬 <b>Deebii Gaaffii Lakkoofsa {ticket_number}f kenname:</b>\n\n"
        "📅 <b>Guyyaa:</b> {sent_at}\n\n"
        "📖 <b>Deebii Ogeessaa:</b>\n\n{answer_text}"
    ),
    "answer_not_ready": (
        "⏳ <b>Gaaffii lakkoofsa {ticket_number}f deebiin ammaaf hin xumuramne.</b>\n\n"
        "Ogeessi gaaffii keessan irratti hojjetaa jira. Akkuma mirkanaa'een asitti isiniif ergama."
    ),

    # Status Labels in Afaan Oromoo
    "status_labels": {
        "NEW": "Gaaffii Haaraa",
        "WAITING_DEPARTMENT": "Gara Dameetti Ergamaa Jira",
        "WAITING_EXPERT": "Ogeessa Eegaa Jira",
        "ASSIGNED": "Ogeessatti Kennameera",
        "IN_PROGRESS": "Deebiin Qophaa'aa Jira",
        "ANSWER_REVIEW": "Mirkaneessa Eegaa Jira",
        "APPROVED": "Deebiin Mirkanaa'eera",
        "COMPLETED": "Xumurameera",
        "REASSIGNED": "Ogeessa Birootti Darbeera",
        "ESCALATED": "Gara Hooggansi Dhimmaatti Darbe",
        "CLOSED": "Cufameera",
    },
}


def get_status_label(status_key: str) -> str:
    return STRINGS["status_labels"].get(status_key, status_key)

