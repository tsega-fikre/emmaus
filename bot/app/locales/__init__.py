"""
Locale manager supporting Amharic (am), English (en), and Afaan Oromoo (om).
"""
from typing import Dict, Any
from bot.app.locales.am import STRINGS as AM_STRINGS
from bot.app.locales.en import STRINGS as EN_STRINGS
from bot.app.locales.om import STRINGS as OM_STRINGS

LOCALES: Dict[str, Dict[str, Any]] = {
    "am": AM_STRINGS,
    "en": EN_STRINGS,
    "om": OM_STRINGS,
}

DEFAULT_LOCALE = "am"
_USER_LANGUAGES: Dict[int, str] = {}


def set_user_language(user_id: int, lang: str) -> None:
    if lang in LOCALES:
        _USER_LANGUAGES[user_id] = lang


def get_user_language(user_id: int) -> str:
    return _USER_LANGUAGES.get(user_id, DEFAULT_LOCALE)


def get_strings(lang: str = "am") -> Dict[str, Any]:
    return LOCALES.get(lang, LOCALES[DEFAULT_LOCALE])


def get_text(key: str, lang: str = "am") -> str:
    strings = get_strings(lang)
    return strings.get(key, AM_STRINGS.get(key, key))


def get_status_label(status_key: str, lang: str = "am") -> str:
    strings = get_strings(lang)
    status_map = strings.get("status_labels", AM_STRINGS.get("status_labels", {}))
    return status_map.get(status_key, status_key)
