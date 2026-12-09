from typing import Optional, Dict, Any, List
import logging
import httpx
from bot.app.config import bot_settings

logger = logging.getLogger(__name__)


class BackendClient:
    def __init__(self, base_url: str = bot_settings.BACKEND_API_URL):
        self.base_url = base_url

    async def get_or_create_user(self, telegram_id: int, full_name: str, username: Optional[str] = None) -> Dict[str, Any]:
        """
        Retrieves or registers user account for this Telegram ID.
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Check if user exists via admin search or special endpoint
            # In our backend, we can query users or create directly
            payload = {
                "full_name": full_name or "ቴሌግራም ተጠቃሚ",
                "telegram_user_id": str(telegram_id),
                "role_names": ["QUESTION_SENDER"],
                "account_status": "ACTIVE",
                "is_active": True,
            }
            # Login/create through internal route or directly
            res = await client.post(f"{self.base_url}/auth/login/json", json={"username": str(telegram_id), "password": ""})
            if res.status_code == 200:
                return res.json()
            return {"user_id": str(telegram_id), "full_name": full_name}

    async def submit_question(
        self,
        telegram_id: int,
        sender_name: str,
        question_text: str,
        question_type: str = "TEXT",
        attachment_ref: Optional[str] = None,
        topic_hint: Optional[str] = None,
        auth_token: Optional[str] = None,
        telegram_update_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        headers = {}
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET

        payload = {
            "question_text": question_text,
            "question_type": question_type,
            "attachment_reference": attachment_ref,
            "sender_telegram_id": str(telegram_id),
            "sender_name": sender_name,
            "topic_hint": topic_hint,
            "telegram_update_id": telegram_update_id,
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(f"{self.base_url}/questions/telegram", json=payload, headers=headers)
            if res.status_code == 201:
                return {"success": True, "data": res.json()}
            return {"success": False, "error": res.text, "status_code": res.status_code}

    async def get_my_questions(
        self,
        telegram_id: int,
        limit: int = 10,
        offset: int = 0,
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Returns the sender's own recent questions using the bot-authenticated endpoint.
        Returns None on error (not an empty list) so callers can distinguish
        a network failure from a genuine empty history.
        """
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self.base_url}/questions/telegram/my",
                    headers=headers,
                    params={"limit": limit, "offset": offset},
                )
                if res.status_code == 200:
                    return res.json()
                logger.warning("get_my_questions failed for telegram_id=%s: %s", telegram_id, res.text)
        except Exception as exc:
            logger.warning("get_my_questions error telegram_id=%s: %s", telegram_id, exc)
        return None

    async def get_question_by_ticket(
        self,
        ticket_number: str,
        telegram_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        headers = {}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET
        if telegram_id is not None:
            headers["X-Telegram-User-Id"] = str(telegram_id)

        async with httpx.AsyncClient(timeout=10.0) as client:
            clean_ticket = ticket_number.strip().upper()
            res = await client.get(f"{self.base_url}/questions/ticket/{clean_ticket}", headers=headers)
            if res.status_code == 200:
                return res.json()
            return None

    async def get_pending_notifications(
        self,
        telegram_id: int,
        auth_token: str,
    ) -> List[Dict[str, Any]]:
        """
        Poll backend for PENDING delivery notifications for this Telegram user.
        Returns list of notification objects with question_id, ticket_number, answer details.
        """
        headers = {"Authorization": f"Bearer {auth_token}"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self.base_url}/notifications",
                    headers=headers,
                    params={"delivery_status": "PENDING", "limit": 10},
                )
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.warning("Failed to fetch notifications for telegram_id=%s: %s", telegram_id, e)
        return []

    async def get_answer_for_question(
        self,
        question_id: str,
        auth_token: str,
    ) -> Optional[Dict[str, Any]]:
        """Fetch the latest approved answer for a question."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self.base_url}/answers/question/{question_id}",
                    headers=headers,
                )
                if res.status_code == 200:
                    answers = res.json()
                    # Return first approved answer
                    for a in answers:
                        if a.get("answer_status") == "APPROVED":
                            return a
        except Exception as e:
            logger.warning("Failed to fetch answer for question_id=%s: %s", question_id, e)
        return None

    async def mark_notification_delivered(
        self,
        notification_id: str,
        auth_token: str,
    ) -> bool:
        """Mark a notification as DELIVERED after Telegram message was sent."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.patch(
                    f"{self.base_url}/notifications/{notification_id}/delivered",
                    headers=headers,
                )
                return res.status_code in [200, 204]
        except Exception as e:
            logger.warning("Failed to mark notification %s delivered: %s", notification_id, e)
        return False

    async def get_my_assignments(
        self,
        auth_token: str,
    ) -> List[Dict[str, Any]]:
        """Fetch pending/accepted assignments for the authenticated expert."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self.base_url}/assignments/my",
                    headers=headers,
                )
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.warning("Failed to fetch assignments: %s", e)
        return []

    async def respond_to_assignment(
        self,
        assignment_id: str,
        action: str,
        reason: Optional[str],
        auth_token: str,
    ) -> Dict[str, Any]:
        """Accept or decline an assignment from the bot (JWT-authenticated path)."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        payload = {"action": action, "reason": reason}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/assignments/{assignment_id}/respond",
                    json=payload,
                    headers=headers,
                )
                if res.status_code == 200:
                    return {"success": True, "data": res.json()}
                return {"success": False, "error": res.text}
        except Exception as e:
            logger.error("Failed to respond to assignment %s: %s", assignment_id, e)
            return {"success": False, "error": str(e)}

    async def consume_link_token(
        self,
        telegram_id: int,
        token: str,
    ) -> Dict[str, Any]:
        """
        Consume a link token to bind this Telegram ID to an expert account.
        Uses X-Bot-Service-Secret + X-Telegram-User-Id headers.
        """
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/users/experts/consume-link-token",
                    headers=headers,
                    params={"token": token},
                )
                if res.status_code == 200:
                    return {"linked": True, **res.json()}
                return {
                    "linked": False,
                    "error": res.json().get("detail", res.text),
                    "status_code": res.status_code,
                }
        except Exception as exc:
            logger.error("consume_link_token error telegram_id=%s: %s", telegram_id, exc)
            return {"linked": False, "error": str(exc)}

    async def telegram_respond_to_assignment(
        self,
        assignment_id: str,
        action: str,
        telegram_id: int,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Accept or decline an assignment via the bot-authenticated endpoint.
        Uses X-Bot-Service-Secret + X-Telegram-User-Id — no JWT required.
        """
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET
        payload = {"action": action, "reason": reason}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/assignments/{assignment_id}/telegram-respond",
                    json=payload,
                    headers=headers,
                )
                if res.status_code == 200:
                    return {"success": True, "data": res.json()}
                return {"success": False, "error": res.text, "status_code": res.status_code}
        except Exception as e:
            logger.error("Failed to telegram-respond to assignment %s: %s", assignment_id, e)
            return {"success": False, "error": str(e)}


    _cached_config: Optional[Dict[str, Any]] = None
    _last_fetch_ts: float = 0.0

    async def record_consent(
        self,
        telegram_id: int,
        question_id: str,
        consent_given: bool,
        language: str = "am",
    ) -> Dict[str, Any]:
        """
        Record explicit sender consent or decline for publication of a question.
        Authenticated via X-Bot-Service-Secret + X-Telegram-User-Id headers.
        Returns {"success": True, ...} or {"success": False, "error": ...}.
        """
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET

        payload = {
            "question_id": question_id,
            "consent_given": consent_given,
            "language": language,
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/consent/telegram",
                    json=payload,
                    headers=headers,
                )
                if res.status_code in (200, 201):
                    data = res.json()
                    return {"success": True, **data}
                return {"success": False, "error": res.text, "status_code": res.status_code}
        except Exception as exc:
            logger.error(
                "record_consent error telegram_id=%s question=%s: %s",
                telegram_id, question_id, exc,
            )
            return {"success": False, "error": str(exc)}

    async def withdraw_consent(
        self,
        telegram_id: int,
        question_id: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Withdraw a previously granted publication consent.
        Authenticated via X-Bot-Service-Secret + X-Telegram-User-Id headers.
        """
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET

        payload = {"question_id": question_id, "reason": reason}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/consent/telegram/withdraw",
                    json=payload,
                    headers=headers,
                )
                if res.status_code == 200:
                    return {"success": True, **res.json()}
                return {"success": False, "error": res.text, "status_code": res.status_code}
        except Exception as exc:
            logger.error(
                "withdraw_consent error telegram_id=%s question=%s: %s",
                telegram_id, question_id, exc,
            )
            return {"success": False, "error": str(exc)}

    async def get_consent_status(
        self,
        telegram_id: int,
        question_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Check the current effective consent status for a question."""
        headers: Dict[str, str] = {"X-Telegram-User-Id": str(telegram_id)}
        if getattr(bot_settings, "BOT_SERVICE_SECRET", None):
            headers["X-Bot-Service-Secret"] = bot_settings.BOT_SERVICE_SECRET
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{self.base_url}/consent/telegram/status/{question_id}",
                    headers=headers,
                )
                if res.status_code == 200:
                    return res.json()
        except Exception as exc:
            logger.warning("get_consent_status error: %s", exc)
        return None

    async def get_public_bot_config(self) -> Optional[Dict[str, Any]]:
        """Fetch active dynamic configuration, maintenance status, and topics from backend with 30s cache."""
        import time
        now = time.time()
        if self._cached_config and (now - self._last_fetch_ts) < 30.0:
            return self._cached_config
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                res = await client.get(f"{self.base_url}/bot-management/public-config")
                if res.status_code == 200:
                    self._cached_config = res.json()
                    self._last_fetch_ts = now
                    return self._cached_config
        except Exception as e:
            logger.debug("Could not fetch dynamic bot config: %s", e)
        return self._cached_config

backend_client = BackendClient()

