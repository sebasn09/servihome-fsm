"""Limits for repeated attempts to sign in.

The attempts are in the memory of this process. They are lost when it restarts, and several processes
would not share them.

The memory is limited to MAX_ATTEMPTS. When it is full, every new attempt is rejected, from any address
and also with the right password, until the oldest one stops counting (15 minutes at most) or another
user signs in. Forgetting attempts instead would let someone with many addresses avoid the limits. The
sessions that are already open are not affected.
"""

import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

WINDOW = 15 * 60
MAX_PER_USERNAME = 5
MAX_PER_ADDRESS = 20
MAX_ATTEMPTS = 10_000


class TooManyAttemptsError(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__("Too many attempts")
        self.retry_after = retry_after


@dataclass(eq=False)
class Attempt:
    time: float
    address: str
    # None when it no longer counts for the username, but still counts for the address.
    username: str | None


class LoginLimits:
    """Nothing is blocked permanently: each attempt stops counting after the time window."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = Lock()
        # Ordered by time.
        self._attempts: deque[Attempt] = deque()

    def __len__(self) -> int:
        return len(self._attempts)

    def start(self, username: str, address: str) -> Attempt:
        """Count an attempt before checking it, so that simultaneous ones cannot exceed the limits.

        Rejected attempts are not counted, because they would extend the wait.
        """
        with self._lock:
            now = self._clock()
            while self._attempts and self._attempts[0].time <= now - WINDOW:
                self._attempts.popleft()

            same_address = [item for item in self._attempts if item.address == address]
            same_username = [item for item in same_address if item.username == username]
            waits = [
                attempts[-limit].time + WINDOW - now
                for attempts, limit in (
                    (same_address, MAX_PER_ADDRESS),
                    (same_username, MAX_PER_USERNAME),
                )
                if len(attempts) >= limit
            ]
            if len(self._attempts) >= MAX_ATTEMPTS:
                waits.append(self._attempts[0].time + WINDOW - now)
            if waits:
                raise TooManyAttemptsError(math.ceil(max(waits)))

            attempt = Attempt(now, address, username)
            self._attempts.append(attempt)
            return attempt

    def succeed(self, attempt: Attempt) -> None:
        """Forget the attempts for that username. The failed ones still count for the address."""
        with self._lock:
            for item in self._attempts:
                if item.address == attempt.address and item.username == attempt.username:
                    if item is not attempt:
                        item.username = None
            if attempt in self._attempts:
                self._attempts.remove(attempt)
