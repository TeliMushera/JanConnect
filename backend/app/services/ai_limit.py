from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException

from app.core.config import settings


_requests: dict[int, deque[float]] = defaultdict(deque)
_lock = Lock()
_window_seconds = 60


def enforce_ai_rate_limit(user_id: int) -> None:
    now = monotonic()
    with _lock:
        requests = _requests[user_id]
        while requests and now - requests[0] >= _window_seconds:
            requests.popleft()
        if len(requests) >= settings.AI_RATE_LIMIT_PER_MINUTE:
            raise HTTPException(
                status_code=429,
                detail="AI request limit reached. Please wait a minute and retry.",
                headers={"Retry-After": "60"},
            )
        requests.append(now)
