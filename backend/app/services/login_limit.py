from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException

from app.core.config import settings

_attempts: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def enforce_login_rate_limit(client_id: str) -> None:
    now = monotonic()
    with _lock:
        attempts = _attempts[client_id]
        while attempts and now - attempts[0] >= 60:
            attempts.popleft()
        if len(attempts) >= settings.LOGIN_RATE_LIMIT_PER_MINUTE:
            raise HTTPException(
                status_code=429,
                detail="Login attempt limit reached. Please wait a minute and retry.",
                headers={"Retry-After": "60"},
            )
        attempts.append(now)
