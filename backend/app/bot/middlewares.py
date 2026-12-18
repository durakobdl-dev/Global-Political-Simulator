"""Admin gating for the Telegram bot (by username, case-insensitive).

ADMIN_USERNAMES (env) is the allow-list; the bot only *tells* allowed
users about /pause and /resume — the real check happens server-side
(admin API rejects a bad key with 403). Keep the list small and
explicit.
"""
from __future__ import annotations

from app.core.config import settings

# Lazy: read env at call time so test env patches and late .env loads work.
def admin_usernames() -> frozenset[str]:
    return settings.admin_usernames()


def is_admin(message) -> bool:
    user = getattr(message, "from_user", None)
    if user is None:
        return False
    username = (getattr(user, "username", None) or "").lower()
    return username in admin_usernames()
