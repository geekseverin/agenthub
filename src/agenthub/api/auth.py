"""Authentification par cle de profil et limite de debit."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, Request

from agenthub.domain import UserContext


class RateLimiter:
    """Fenetre glissante d'une minute, par cle."""

    def __init__(self, per_minute: int) -> None:
        self._per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            window = self._hits[key]
            while window and window[0] < now - 60:
                window.popleft()
            if len(window) >= self._per_minute:
                return False
            window.append(now)
            return True


def resolve_user(request: Request, x_api_key: str = Header(default="")) -> UserContext:
    """Transforme la cle d'API en identite. Le role vient d'ici, jamais du message."""
    ctx = request.app.state.context
    profile = ctx.config.profile_by_key(x_api_key)
    if profile is None:
        raise HTTPException(status_code=401, detail="Cle d'API inconnue.")

    limiter: RateLimiter = request.app.state.rate_limiter
    if not limiter.check(x_api_key):
        raise HTTPException(status_code=429, detail="Trop de requetes, patientez une minute.")

    return UserContext(user_id=profile.user_id, nom=profile.nom, role=profile.role)
