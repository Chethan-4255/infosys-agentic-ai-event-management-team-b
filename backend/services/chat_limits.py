"""How many messages people may send to the assistant, so nobody can run up the LLM bill.

Every message costs LLM calls, and the chat works without logging in. So:

- a logged-in attendee may send ``CHAT_LIMIT_PER_USER`` messages per window,
- a visitor who is not logged in may send ``CHAT_LIMIT_PER_GUEST``, counted by IP address,
- all such visitors together may send ``CHAT_LIMIT_ALL_GUESTS``, which caps the cost
  even when someone hides behind many addresses,
- hosts (ADMIN) have no limit.

The window is ``CHAT_LIMIT_WINDOW_HOURS`` long and moves with time: a message stops
counting that many hours after it was sent. Logged-in and overall counts come from the
recorded chat turns in the database, so they survive restarts. The count per IP
address is kept in memory, so it starts again after a restart.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from core.config import get_settings
from database.session import session_scope
from database.types import as_utc
from models import User
from observability.logger import get_logger
from services import agent_log_service

logger = get_logger("services.chat_limits")

INDIA_TIME = timezone(timedelta(hours=5, minutes=30))

_guest_messages: dict[str, deque[float]] = {}
_guest_lock = threading.Lock()


class ChatLimitReached(Exception):
    """Raised when a message would go over a limit. The message says when to try again."""

    def __init__(self, message: str, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = max(1, retry_after_seconds)


def _when(moment: datetime) -> str:
    """'7 Dec, 3:40 pm' in India Standard Time."""
    local = moment.astimezone(INDIA_TIME)
    return f"{local.day} {local.strftime('%b')}, {local.strftime('%I:%M %p').lstrip('0').lower()}"


def _limit_reached(used: int, limit: int, hours: int, free_at: datetime, who: str) -> ChatLimitReached:
    seconds = int((free_at - datetime.now(timezone.utc)).total_seconds())
    return ChatLimitReached(
        f"{who} {used} messages to the assistant in the last {hours} hours, which is the limit. "
        f"You can send more after {_when(free_at)}.",
        seconds,
    )


def _check_guest_address(address: str, limit: int, window_seconds: int, hours: int) -> None:
    """Count one message from this address, or raise when it already used its share."""
    now = time.time()
    with _guest_lock:
        sent = _guest_messages.setdefault(address, deque())
        while sent and sent[0] <= now - window_seconds:
            sent.popleft()
        if len(sent) >= limit:
            free_at = datetime.fromtimestamp(sent[0] + window_seconds, tz=timezone.utc)
            raise _limit_reached(len(sent), limit, hours, free_at, "You have sent")
        sent.append(now)
        # Forget addresses that have gone quiet, so the table does not grow forever.
        if len(_guest_messages) > 10_000:
            for key in [key for key, times in _guest_messages.items() if not times or times[-1] <= now - window_seconds]:
                _guest_messages.pop(key, None)


def check_chat_limit(user: User | None, client_address: str | None) -> None:
    """Raise ChatLimitReached when this message would go over a limit.

    A failure to read the counts is logged and the message is let through: a broken
    counter should not take the assistant down.
    """
    settings = get_settings()
    if user is not None and user.role == "ADMIN":
        return
    hours = settings.chat_limit_window_hours
    since = datetime.now(timezone.utc) - timedelta(hours=hours)

    try:
        with session_scope() as session:
            if user is not None:
                used, oldest = agent_log_service.count_runs_since(session, since, user.id)
                if used >= settings.chat_limit_per_user and oldest is not None:
                    raise _limit_reached(
                        used, settings.chat_limit_per_user, hours,
                        as_utc(oldest) + timedelta(hours=hours), "You have sent",
                    )
                return
            used, oldest = agent_log_service.count_runs_since(session, since, None)
            if used >= settings.chat_limit_all_guests and oldest is not None:
                free_at = as_utc(oldest) + timedelta(hours=hours)
                raise ChatLimitReached(
                    "The assistant has answered as many visitors as it can for now. "
                    f"Log in to keep chatting, or try again after {_when(free_at)}.",
                    int((free_at - datetime.now(timezone.utc)).total_seconds()),
                )
    except ChatLimitReached:
        raise
    except Exception as exc:
        logger.warning("Could not check the chat limits: %s", exc)
        if user is not None:
            return

    _check_guest_address(
        client_address or "unknown", settings.chat_limit_per_guest, hours * 3600, hours
    )
