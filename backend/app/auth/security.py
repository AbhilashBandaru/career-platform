"""Password hashing, session tokens and the failed-attempt limit."""
import hashlib
import threading
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()  # Argon2id
# Checked when an email is unknown, so both cases take about the same time.
DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    """Only this hash is stored, so a database leak does not reveal live sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


class AttemptLimiter:
    """At most `limit` attempts per key inside `window` seconds.

    Kept in memory: correct for one server process, and reset by a restart.
    """

    def __init__(self, limit: int = 5, window: int = 900, clock=time.monotonic):
        self.limit, self.window, self._clock = limit, window, clock
        self._attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def try_acquire(self, key: str) -> bool:
        """Record an attempt. False means the key is over its limit."""
        with self._lock:
            now = self._clock()
            recent = [t for t in self._attempts.get(key, []) if now - t < self.window]
            allowed = len(recent) < self.limit
            if allowed:
                recent.append(now)
            self._attempts[key] = recent
            return allowed

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._attempts.clear()


password_attempts = AttemptLimiter()
