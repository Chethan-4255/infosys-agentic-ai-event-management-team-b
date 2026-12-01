"""The logged-in user on whose behalf the agent is running tools.

The chat endpoint passes the authenticated user into the agent. While a tool runs,
the tool can ask who that user is, so "register me" registers the right person and
admin-only actions are refused for everyone else.

    from agent.context import require_agent_admin, require_agent_user

    actor = require_agent_user()     # any logged-in user, or PermissionDeniedError
    admin = require_agent_admin()    # ADMIN only, or PermissionDeniedError
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from typing import Any, Iterator

from services.exceptions import PermissionDeniedError

ADMIN_ROLE = "ADMIN"


@dataclass(frozen=True)
class AgentUser:
    """The few facts about the logged-in user that the agent and its tools need."""

    id: int
    name: str
    email: str
    role: str

    @property
    def is_admin(self) -> bool:
        """Return True when the user has the ADMIN role."""
        return self.role == ADMIN_ROLE

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary that can be stored in the agent state."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> AgentUser | None:
        """Rebuild the user from the agent state. Returns None when no user was stored."""
        if not data:
            return None
        return cls(id=data["id"], name=data["name"], email=data["email"], role=data["role"])


_current_user: ContextVar[AgentUser | None] = ContextVar("agent_user", default=None)


@contextmanager
def agent_user_context(user: AgentUser | None) -> Iterator[None]:
    """Make ``user`` the acting user for every tool called inside the ``with`` block."""
    token = _current_user.set(user)
    try:
        yield
    finally:
        _current_user.reset(token)


def get_agent_user() -> AgentUser | None:
    """Return the acting user, or None when a tool is called outside a chat request."""
    return _current_user.get()


def require_agent_user() -> AgentUser:
    """Return the acting user.

    Raises:
        PermissionDeniedError: no user is logged in.
    """
    user = _current_user.get()
    if user is None:
        raise PermissionDeniedError("You must be logged in to do this.")
    return user


def require_agent_admin() -> AgentUser:
    """Return the acting user only if they are an admin.

    Raises:
        PermissionDeniedError: no user is logged in, or the user is not an admin.
    """
    user = require_agent_user()
    if not user.is_admin:
        raise PermissionDeniedError("Only an admin can do this.")
    return user
