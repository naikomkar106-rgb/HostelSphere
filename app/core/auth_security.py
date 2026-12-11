"""Session signing, CSRF proof and login throttling."""

import hashlib
import hmac
import math
import re
from collections import OrderedDict
from dataclasses import dataclass
from secrets import token_hex
from threading import Lock
from time import monotonic, time

import jwt

SESSION_SECONDS = 8 * 60 * 60
SESSION_COOKIE = "hostelsphere_session"
ALGORITHM = "HS256"
ISSUER = "hostelsphere"
AUDIENCE = "hostelsphere-browser"
SESSION_ID = re.compile(r"[0-9a-f]{32}")
ACCOUNT_VERSION = re.compile(r"[0-9a-f]{64}")
SUBJECT = re.compile(r"[1-9][0-9]{0,18}")


@dataclass(frozen=True)
class SessionClaims:
    account_id: int
    session_id: str
    account_version: str


class SessionSecurity:
    def __init__(self, secret: bytes) -> None:
        if len(secret) < 32:
            raise ValueError("The JWT signing secret must contain at least 32 bytes.")
        self._key = secret
        self._csrf_key = hmac.digest(secret, b"hostelsphere/csrf/v1", "sha256")
        self._account_key = hmac.digest(secret, b"hostelsphere/account/v1", "sha256")

    def _account_version(self, account_id: int, created_at: str, session_version: int = 0) -> str:
        return hmac.new(self._account_key, f"{account_id}:{created_at}:{session_version}".encode("ascii"),
                        hashlib.sha256).hexdigest()

    def issue(self, account_id: int, created_at: str, session_version: int = 0) -> tuple[str, SessionClaims]:
        claims = SessionClaims(account_id, token_hex(16), self._account_version(account_id, created_at, session_version))
        now = int(time())
        token = jwt.encode(
            {"sub": str(account_id), "jti": claims.session_id, "av": claims.account_version, "iat": now,
             "exp": now + SESSION_SECONDS, "iss": ISSUER, "aud": AUDIENCE},
            self._key, algorithm=ALGORITHM,
        )
        return token, claims

    def verify(self, token: str | None) -> SessionClaims | None:
        if not token or len(token) > 2048:
            return None
        try:
            payload = jwt.decode(
                token, self._key, algorithms=[ALGORITHM], issuer=ISSUER, audience=AUDIENCE,
                options={"require": ["sub", "jti", "av", "iat", "exp", "iss", "aud"], "strict_aud": True},
            )
        except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
            return None
        subject, session_id = payload["sub"], payload["jti"]
        version = payload["av"]
        issued, expiry = payload["iat"], payload["exp"]
        if not (isinstance(subject, str) and SUBJECT.fullmatch(subject)
                and int(subject) <= 2**63 - 1
                and isinstance(session_id, str) and SESSION_ID.fullmatch(session_id)
                and isinstance(version, str) and ACCOUNT_VERSION.fullmatch(version)
                and type(issued) is int and type(expiry) is int
                and expiry - issued == SESSION_SECONDS):
            return None
        return SessionClaims(int(subject), session_id, version)

    def matches_account(self, claims: SessionClaims, created_at: str, session_version: int = 0) -> bool:
        return hmac.compare_digest(claims.account_version, self._account_version(claims.account_id, created_at, session_version))

    def csrf_token(self, claims: SessionClaims) -> str:
        message = f"{claims.account_id}:{claims.session_id}".encode("ascii")
        return hmac.new(self._csrf_key, message, hashlib.sha256).hexdigest()

    def verify_csrf(self, claims: SessionClaims, token: str | None) -> bool:
        return bool(token and len(token) == 64 and token.isascii()
                    and hmac.compare_digest(self.csrf_token(claims), token))


class LoginRateLimiter:
    """Bounded, process-local fixed windows, reserved before checking credentials."""

    def __init__(self, limit: int = 5, window: int = 60, max_clients: int = 4096,
                 clock=monotonic) -> None:
        self._limit = limit
        self._window = window
        self._max_clients = max_clients
        self._clock = clock
        self._lock = Lock()
        self._entries: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def retry_after(self, client: str) -> int | None:
        with self._lock:
            now = self._clock()
            while self._entries:
                first = next(iter(self._entries))
                if self._entries[first][0] > now:
                    break
                self._entries.popitem(last=False)
            entry = self._entries.get(client)
            if entry is None:
                if len(self._entries) >= self._max_clients:
                    earliest, _ = next(iter(self._entries.values()))
                    return max(1, math.ceil(earliest - now))
                self._entries[client] = (now + self._window, 1)
                return None
            expiry, attempts = entry
            if attempts >= self._limit:
                return max(1, math.ceil(expiry - now))
            self._entries[client] = (expiry, attempts + 1)
            return None
