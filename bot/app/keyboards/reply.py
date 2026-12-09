from typing import Optional, Dict, Any, List
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from bot.app.locales import get_strings


# ==============================================================================
# User-Facing Department Selection Catalog (3 Official Departments)
# ==============================================================================
USER_TOPICS: List[Dict[str, Any]] = [
    {
        "code": "faith",
        "label_am": "ዕቅበተ እምነት",
        "label_en": "ዕቅበተ እምነት",
        "label_om": "ዕቅበተ እምነት",
        "description": "ሃይማኖታዊ ዙሪያ የሚጠየቁ ጥያቄዎች address የሚደረጉበት ነው",
    },
    {
        "code": "psychology",
        "label_am": "Psychology",
        "label_en": "Psychology",
        "label_om": "Psychology",
        "description": "ስነልቦና የአዕምሮ ጭንቀት እና መሰል psychological ችግሮች የመፍትሔ ሀሳብ እና የማማከር አገልግሎት የሚያገኙበት ነው",
    },
    {
        "code": "life",
        "label_am": "የሕይወት",
        "label_en": "የሕይወት",
        "label_om": "የሕይወት",
        "description": "ከመንፈሳዊ የህይወት ጉዳዩች ጋር በተያያዘ የንሰሀ አባት ማገናኘት, የቅዱስ ቅድመ ዝግጅትን በተመለከተ ለጥያቄዎቾ መልስ የሚያገኙበት ነው",
    },
]


def get_topics_inline_keyboard(lang: str = "am", dynamic_topics: Optional[List[Dict[str, Any]]] = None) -> InlineKeyboardMarkup:
    """
    Renders the 3 official department selection buttons.
    Always includes an explicit 'Back to Main Menu' navigation button.
    """
    topics = USER_TOPICS
    keyboard = []
    for topic in topics:
        if not topic.get("is_active", True):
            continue
        if "labels" in topic and isinstance(topic["labels"], dict):
            label = topic["labels"].get(lang) or topic["labels"].get("am") or topic.get("code")
        else:
            label = topic.get(f"label_{lang}", topic.get("label_am", topic.get("code")))
        keyboard.append([InlineKeyboardButton(text=label, callback_data=f"topic_{topic['code']}")])

    back_label = (
        "⬅️ ወደ ዋናው ማውጫ ተመለስ" if lang == "am"
        else "⬅️ Back to Main Menu" if lang == "en"
        else "⬅️ Gara Baafata Duraatti"
    )
    keyboard.append([InlineKeyboardButton(text=back_label, callback_data="back_to_main")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_topic_label(topic_code: str, lang: str = "am", dynamic_topics: Optional[List[Dict[str, Any]]] = None) -> str:
    """Returns localized display label for one of the 3 official departments."""
    for topic in USER_TOPICS:
        if topic["code"] == topic_code:
            return topic.get(f"label_{lang}", topic.get("label_am", topic.get("code")))
    return ""


def get_main_menu_keyboard(lang: str = "am") -> ReplyKeyboardMarkup:
    strings = get_strings(lang)
    keyboard = [
        [
            KeyboardButton(text=strings["btn_send_question"]),
            KeyboardButton(text=strings["btn_check_status"]),
        ],
        [
            KeyboardButton(text=strings["btn_view_answer"]),
            KeyboardButton(text=strings["btn_my_questions"]),
        ],
        [
            KeyboardButton(text=strings["btn_language"]),
            KeyboardButton(text=strings["btn_help"]),
        ],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_cancel_keyboard(lang: str = "am") -> ReplyKeyboardMarkup:
    strings = get_strings(lang)
    keyboard = [
        [KeyboardButton(text=strings["btn_cancel"])],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_language_inline_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text="🇪🇹 አማርኛ", callback_data="setlang_am"),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="setlang_en"),
        ],
        [
            InlineKeyboardButton(text="🌳 Afaan Oromoo", callback_data="setlang_om"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)
