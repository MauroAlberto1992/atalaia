"""Single-operator login (security hardening, see docs/phases/phase-security-spec.md).

The password comes from MINICOP_PASSWORD (.env). Only a salted scrypt hash of
it is kept in memory. A successful POST /login creates a random session token,
sent back as an HttpOnly, SameSite=Strict cookie; every API call and the
/live WebSocket must carry it.

No password configured = login off. That is allowed only when the service is
published on localhost (MINICOP_BIND, default 127.0.0.1): anyone who can reach
it is already on this machine. On any other bind the service refuses to start
without a password.

Pure logic plus the FastAPI glue; no new dependency (hashlib, secrets, hmac).
"""

import hashlib
import hmac
import logging
import secrets
import time
from collections import deque
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

COOKIE = "minicop_session"
SESSION_TTL_S = 12 * 3600
# Login attempts: at most this many failures per client in the window, then 429.
MAX_FAILURES = 5
FAILURE_WINDOW_S = 60
LOCAL_BINDS = {"127.0.0.1", "localhost", "::1"}


def _scrypt(password: str, salt: bytes) -> bytes:
    # n=2**14, r=8, p=1: the standard interactive-login parameters (~16 MB, ~50 ms).
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


class ConfigError(RuntimeError):
    pass


@dataclass
class Auth:
    """Holds the password hash, the live sessions and the failure counters."""

    _salt: bytes = b""
    _hash: bytes = b""
    enabled: bool = False
    _sessions: dict[str, float] = field(default_factory=dict)  # token -> expiry (monotonic)
    _failures: dict[str, deque[float]] = field(default_factory=dict)

    @classmethod
    def from_settings(cls, password: str | None, bind: str) -> "Auth":
        password = (password or "").strip()
        if not password:
            if bind.strip() not in LOCAL_BINDS:
                raise ConfigError(
                    f"MINICOP_BIND={bind} publishes the service beyond this machine: "
                    "set MINICOP_PASSWORD in .env (or keep MINICOP_BIND=127.0.0.1)"
                )
            log.warning("Login is OFF: no MINICOP_PASSWORD, service published on %s only", bind)
            return cls()
        if len(password) < 10:
            raise ConfigError("MINICOP_PASSWORD must be at least 10 characters")
        salt = secrets.token_bytes(16)
        return cls(_salt=salt, _hash=_scrypt(password, salt), enabled=True)

    # ---- passwords and sessions --------------------------------------------------

    def check_password(self, attempt: str) -> bool:
        # Constant-time comparison of the hashes: no timing hint about the password.
        return self.enabled and hmac.compare_digest(_scrypt(attempt, self._salt), self._hash)

    def new_session(self) -> str:
        token = secrets.token_urlsafe(32)  # 256 bits
        now = time.monotonic()
        self._sessions = {t: exp for t, exp in self._sessions.items() if exp > now}
        self._sessions[token] = now + SESSION_TTL_S
        return token

    def valid(self, token: str | None) -> bool:
        if not self.enabled:
            return True
        if not token:
            return False
        expiry = self._sessions.get(token)
        if expiry is None or expiry <= time.monotonic():
            self._sessions.pop(token or "", None)
            return False
        return True

    def end_session(self, token: str | None) -> None:
        self._sessions.pop(token or "", None)

    # ---- password guessing -----------------------------------------------------

    def blocked(self, client: str) -> bool:
        window = self._failures.get(client)
        if not window:
            return False
        cutoff = time.monotonic() - FAILURE_WINDOW_S
        while window and window[0] < cutoff:
            window.popleft()
        return len(window) >= MAX_FAILURES

    def record_failure(self, client: str) -> None:
        self._failures.setdefault(client, deque()).append(time.monotonic())
        log.warning("Failed login from %s", client)  # never the password

    def clear_failures(self, client: str) -> None:
        self._failures.pop(client, None)


def same_origin(origin: str | None, host: str | None) -> bool:
    """A browser WebSocket carries the page's Origin; it must be this site.
    (Browsers don't apply CORS to WebSockets, so without this check any web
    page open in the operator's browser could open /live with their cookie.)"""
    if not origin or not host:
        return False
    netloc = origin.split("://", 1)[-1].rstrip("/")
    return hmac.compare_digest(netloc.lower(), host.lower())
