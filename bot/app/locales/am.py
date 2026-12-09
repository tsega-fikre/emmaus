"""
Complete Amharic localization resource catalog for the Telegram Bot.
"""

STRINGS = {
    # General & Greetings
    "welcome": (
        "✝️ <b>እንኳን ወደ የሊቃውንትና ባለሙያዎች የጥያቄና መልስ አገልግሎት በደህና መጡ!</b>\n\n"
        "ይህ መድረክ በኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተክርስቲያን እውቅና በተሰጣቸው ሊቃውንትና ብቁ የሙያ ባለሙያዎች ብቻ ምላሽ የሚሰጥበት ነው።\n\n"
        "የሚፈልጉትን አገልግሎት ከታች ካሉት አዝራሮች ይምረጡ፦"
    ),
    "help": (
        "<b>📖 የአጠቃቀም መመሪያ፦</b>\n\n"
        "1. <b>ጥያቄ መላክ፦</b> የጽሑፍ ወይም የድምፅ መልእክትዎን ይላኩ፤ ስርዓቱ የጥያቄ መለያ ቁጥር ይሰጥዎታል።\n"
        "2. <b>የጥያቄዬን ሁኔታ ማየት፦</b> የጥያቄ ቁጥርዎን በማስገባት ጥያቄዎ የደረሰበትን ደረጃ መከታተል ይችላሉ።\n"
        "3. <b>የተሰጠኝን መልስ ማየት፦</b> በባለሙያ ተዘጋጅቶ የጸደቀውን ምላሽ በግል ማየት ይችላሉ።\n\n"
        "<i>ማሳሰቢያ፦ ሁሉም ምላሾች የሚሰጡት በሰው ባለሙያዎች ብቻ ነው።</i>"
    ),
    # Menu Buttons
    "btn_send_question": "✍️ ጥያቄ መላክ",
    "btn_check_status": "🔍 የጥያቄዬን ሁኔታ ማየት",
    "btn_view_answer": "📬 የተሰጠኝን መልስ ማየት",
    "btn_my_questions": "📋 የቀድሞ ጥያቄዎቼ",
    "btn_language": "🌐 ቋንቋ / Language",
    "btn_help": "ℹ️ እገዛ",
    "btn_cancel": "❌ ሰርዝ",
    "lang_prompt": "🌐 <b>እባክዎ የመረጡትን ቋንቋ ይምረጡ / Please choose your language:</b>",
    "lang_selected": "✅ <b>ቋንቋዎ በተሳካ ሁኔታ ወደ አማርኛ ተቀይሯል።</b>",
    "canceled": "እርምጃው ተሰርዟል።",

    # Question Submission Flow
    "select_topic_prompt": "ምን ዓይነት ጥያቄ ነው ያለዎት? ከታች ያለውን ርዕስ ይምረጡ፦",
    "topic_selected_prompt": (
        "ርዕስ፦ <b>{topic}</b>\n\n"
        "✍️ <b>እባክዎ ጥያቄዎን በጽሑፍ ወይም በድምፅ መልእክት ይላኩ።</b>\n\n"
        "<i>ጥያቄዎ በሚስጥር ተይዞ ለብቁ የቤተክርስቲያን ባለሙያዎች ይተላለፋል።</i>"
    ),
    "btn_back_to_main": "⬅️ ወደ ዋናው ማውጫ ተመለስ",
    "ask_question_prompt": (
        "✍️ <b>እባክዎ ጥያቄዎን በግልጽ ጽፈው ወይም በድምፅ መልእክት ይላኩ።</b>\n\n"
        "የሚላኩት ጥያቄ በሚስጥር ተይዞ ለብቁ ባለሙያዎች ይተላለፋል።"
    ),
    "question_received": (
        "✅ <b>ጥያቄዎ በተሳካ ሁኔታ ተቀብሏል!</b>\n\n"
        "🎫 <b>የጥያቄ ቁጥርዎ፦</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>የጥያቄው ርዕስ፦</b> {topic}\n"
        "📊 <b>ወቅታዊ ሁኔታ፦</b> {status}\n\n"
        "<i>እባክዎ ይህንን የጥያቄ ቁጥር ይያዙ፤ መልስ ሲዘጋጅ በዚሁ ቁጥር ማግኘት ይችላሉ።</i>"
    ),
    "question_error": "ይቅርታ፤ ጥያቄዎን በማስመዝገብ ላይ ችግር አጋጥሟል። እባክዎ ጥቂት ቆይተው እንደገና ይሞክሩ።",

    # My Questions Flow
    "my_questions_header": "📋 <b>ቅርብ ጊዜ ጥያቄዎቼ፦</b>\n\n",
    "my_questions_empty": "📭 <b>ገና ምንም ጥያቄ አላቀረቡም።</b>\n\nጥያቄ ለመላክ <b>✍️ ጥያቄ መላክ</b> ይምረጡ።",
    "my_questions_item": "🎫 <code>{ticket_number}</code> — {status} | {created_at}\n📝 {question_preview}\n",
    "my_questions_error": "ጥያቄዎቼን ማምጣት አልተቻለም። እባክዎ ጥቂት ቆይተው እንደገና ይሞክሩ።",
    "my_questions_more": "\n<i>({total} ጥያቄዎች አሉ፤ ቅርብ ጊዜዎቹ 10 ቀርቧል።)</i>",

    # Status Check Flow
    "prompt_ticket_number": "እባክዎ ሁኔታውን ማየት የሚፈልጉትን የጥያቄ ቁጥር (ለምሳሌ፦ <code>TKT-2026-12345</code>) ያስገቡ፦",
    "ticket_not_found": "ይቅርታ፤ ያስገቡት የጥያቄ ቁጥር አልተገኘም። እባክዎ ቁጥሩን በትክክል ያረጋግጡ።",
    "status_report": (
        "📋 <b>የጥያቄ መረጃ፦</b>\n\n"
        "🎫 <b>ቁጥር፦</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>ርዕስ፦</b> {topic}\n"
        "📌 <b>የጥያቄ ሁኔታ፦</b> {status}\n"
        "📅 <b>የተላከበት ቀን፦</b> {created_at}\n\n"
        "📝 <b>የቀረበው ጥያቄ፦</b>\n<i>{question_text}</i>"
    ),

    # Answer View Flow
    "answer_ready_header": (
        "📬 <b>ለጥያቄ ቁጥር {ticket_number} የተሰጠ ምላሽ፦</b>\n\n"
        "📅 <b>ቀን፦</b> {sent_at}\n\n"
        "📖 <b>የባለሙያው ምላሽ፦</b>\n\n{answer_text}"
    ),
    "answer_not_ready": (
        "⏳ <b>ለጥያቄ ቁጥር {ticket_number} ገና ምላሽ አልተጠናቀቀም።</b>\n\n"
        "ባለሙያው በጥያቄዎ ላይ እየሰራ ይገኛል። መልሱ እንደጸደቀ እዚሁ ይደርስዎታል።"
    ),

    # Status Labels in Amharic
    "status_labels": {
        "NEW": "አዲስ ጥያቄ",
        "WAITING_DEPARTMENT": "ወደ ዘርፍ በመላክ ላይ",
        "WAITING_EXPERT": "ባለሙያ በመጠበቅ ላይ",
        "ASSIGNED": "ለባለሙያ ተሰጥቷል",
        "IN_PROGRESS": "በመልስ ዝግጅት ላይ",
        "ANSWER_REVIEW": "ግምገማ በመጠበቅ ላይ",
        "APPROVED": "መልሱ ጸድቋል",
        "COMPLETED": "ተጠናቋል",
        "REASSIGNED": "ወደ ሌላ ባለሙያ ተላልፏል",
        "ESCALATED": "ወደ ከፍተኛ ኃላፊ ተልኳል",
        "CLOSED": "ተዘግቷል",
    },
}


def get_status_label(status_key: str) -> str:
    return STRINGS["status_labels"].get(status_key, status_key)

