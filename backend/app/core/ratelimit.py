"""In-memory sliding-window limiter for login attempts (NFR-SEC-07, DE-SEC-02).

Per process: fine for a single API replica. Move to PostgreSQL/Redis before scaling out.
"""

import threading
import time
from collections import defaultdict, deque

from app.core.config import get_settings
from app.core.errors import ApiError


class LoginRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, login: str, ip: str | None) -> None:
        settings = get_settings()
        key = f"{login.strip().lower()}|{ip or '-'}"
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > settings.login_rate_window_sec:
                hits.popleft()
            if len(hits) >= settings.login_rate_limit:
                retry = int(settings.login_rate_window_sec - (now - hits[0])) + 1
                raise ApiError(
                    429,
                    "TOO_MANY_ATTEMPTS",
                    "Too many login attempts",
                    f"Retry in {retry} s",
                    extra={"retry_after": retry},
                )
            hits.append(now)

    def reset(self, login: str | None = None, ip: str | None = None) -> None:
        with self._lock:
            if login is None:
                self._hits.clear()
            else:
                self._hits.pop(f"{login.strip().lower()}|{ip or '-'}", None)


login_limiter = LoginRateLimiter()
