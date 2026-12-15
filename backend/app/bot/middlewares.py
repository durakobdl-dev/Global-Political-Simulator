"""Admin-key gating for aiogram.

The bot trusts the local FastAPI server for the real check (admin
endpoints reject a bad key with 403); this middleware only decides
which user ids may even be *told* they can pause/resume. Keep the set
small and explicit.
"""
from __future__ import annotations

import os

ADMIN_USER_IDS = {
    int(v) for v in os.environ.get("GPS_ADMIN_USER_IDS", "1").split(",") if v.strip()
}


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_USER_IDS
