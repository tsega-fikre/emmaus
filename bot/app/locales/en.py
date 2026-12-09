"""
English localization resource catalog for the Telegram Bot.
"""

STRINGS = {
    # General & Greetings
    "welcome": (
        "✝️ <b>Welcome to the Expert & Scholar Q&A Platform!</b>\n\n"
        "This platform connects you with verified scholars and certified professional experts for reliable answers.\n\n"
        "Please select a service below:"
    ),
    "help": (
        "<b>📖 Instructions:</b>\n\n"
        "1. <b>Send Question:</b> Submit your text or voice message; you will receive a ticket number.\n"
        "2. <b>Check Status:</b> Enter your ticket number to view the current progress.\n"
        "3. <b>View Answer:</b> Read the approved answer written by your assigned expert.\n\n"
        "<i>Note: All answers are written solely by human experts.</i>"
    ),
    # Menu Buttons
    "btn_send_question": "✍️ Send Question",
    "btn_check_status": "🔍 Check Status",
    "btn_view_answer": "📬 View Answer",
    "btn_my_questions": "📋 My Questions",
    "btn_language": "🌐 Language / ቋንቋ",
    "btn_help": "ℹ️ Help",
    "btn_cancel": "❌ Cancel",
    "lang_prompt": "🌐 <b>Please choose your preferred language / እባክዎ ቋንቋ ይምረጡ:</b>",
    "lang_selected": "✅ <b>Your language has been set to English.</b>",
    "canceled": "Action cancelled.",

    # Question Submission Flow
    "select_topic_prompt": "What would you like to ask about? Please select a topic below:",
    "topic_selected_prompt": (
        "Topic: <b>{topic}</b>\n\n"
        "✍️ <b>Please write or send a voice message with your question.</b>\n\n"
        "<i>Your question will be kept strictly confidential and routed to qualified church experts.</i>"
    ),
    "btn_back_to_main": "⬅️ Back to Main Menu",
    "ask_question_prompt": (
        "✍️ <b>Please write or send a voice message with your question.</b>\n\n"
        "Your submission will be kept strictly confidential and routed to qualified experts."
    ),
    "question_received": (
        "✅ <b>Your question has been received!</b>\n\n"
        "🎫 <b>Ticket Number:</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>Topic:</b> {topic}\n"
        "📊 <b>Status:</b> {status}\n\n"
        "<i>Please save this ticket number to check the status or view the response.</i>"
    ),
    "question_error": "Sorry, an error occurred while processing your question. Please try again shortly.",

    # My Questions Flow
    "my_questions_header": "📋 <b>My Recent Questions:</b>\n\n",
    "my_questions_empty": "📭 <b>You have not submitted any questions yet.</b>\n\nTo send a question, tap <b>✍️ Send Question</b>.",
    "my_questions_item": "🎫 <code>{ticket_number}</code> — {status} | {created_at}\n📝 {question_preview}\n",
    "my_questions_error": "Could not load your questions. Please try again shortly.",
    "my_questions_more": "\n<i>({total} questions found; showing the 10 most recent.)</i>",

    # Status Check Flow
    "prompt_ticket_number": "Please enter your ticket number (e.g., <code>TKT-2026-12345</code>):",
    "ticket_not_found": "Sorry, ticket number was not found. Please double-check and try again.",
    "status_report": (
        "📋 <b>Ticket Details:</b>\n\n"
        "🎫 <b>Ticket:</b> <code>{ticket_number}</code>\n"
        "🏷️ <b>Topic:</b> {topic}\n"
        "📌 <b>Status:</b> {status}\n"
        "📅 <b>Date Submitted:</b> {created_at}\n\n"
        "📝 <b>Question Text:</b>\n<i>{question_text}</i>"
    ),

    # Answer View Flow
    "answer_ready_header": (
        "📬 <b>Answer for Ticket {ticket_number}:</b>\n\n"
        "📅 <b>Date:</b> {sent_at}\n\n"
        "📖 <b>Expert Answer:</b>\n\n{answer_text}"
    ),
    "answer_not_ready": (
        "⏳ <b>The answer for ticket {ticket_number} is still being prepared.</b>\n\n"
        "The expert is actively reviewing your question. You will be notified once it is approved."
    ),

    # Status Labels in English
    "status_labels": {
        "NEW": "New Question",
        "WAITING_DEPARTMENT": "Routing to Department",
        "WAITING_EXPERT": "Waiting for Expert",
        "ASSIGNED": "Assigned to Expert",
        "IN_PROGRESS": "In Progress",
        "ANSWER_REVIEW": "Pending Approval",
        "APPROVED": "Answer Approved",
        "COMPLETED": "Completed",
        "REASSIGNED": "Reassigned",
        "ESCALATED": "Escalated",
        "CLOSED": "Closed",
    },
}


def get_status_label(status_key: str) -> str:
    return STRINGS["status_labels"].get(status_key, status_key)

