"""In-process quotas shared by the API worker's threads."""

from collections.abc import Callable
from math import ceil
from threading import Lock
from time import monotonic


class TokenBucket:
    """Allow an initial minute's burst, then refill continuously."""

    def __init__(self, rpm: int, clock: Callable[[], float] = monotonic):
        self.rpm = rpm
        self.clock = clock
        self.updated = clock()
        self.tokens = float(rpm)
        self.lock = Lock()

    def retry_after(self) -> int:
        """Spend one token or return the wait in seconds."""
        with self.lock:
            now = self.clock()
            self.tokens = min(self.rpm, self.tokens + (now - self.updated) * self.rpm / 60)
            self.updated = now
            if self.tokens < 1:
                return ceil((1 - self.tokens) * 60 / self.rpm)
            self.tokens -= 1
            return 0
