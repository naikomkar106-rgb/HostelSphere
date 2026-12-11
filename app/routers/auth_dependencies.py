"""HTTP authentication and CSRF dependencies for protected routes."""

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request

from app.core.auth_security import SESSION_COOKIE, SessionClaims
from app.services.authentication import Identity, Role
from app.services.authorization import has_role

SAFE_METHODS = frozenset(("GET", "HEAD", "OPTIONS"))


class AuthProblem(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after: int | None = None) -> None:
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


@dataclass(frozen=True)
class AuthSession:
    identity: Identity
    claims: SessionClaims


def origin_of(url: str, *, origin_only: bool = False) -> tuple[str, str, int] | None:
    try:
        parsed = urlsplit(url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or (origin_only and (parsed.path not in ("", "/") or parsed.query or parsed.fragment))):
            return None
        port = parsed.port
        if port == 0:
            return None
    except ValueError:
        return None
    return parsed.scheme, parsed.hostname, port or (443 if parsed.scheme == "https" else 80)


def require_same_origin(request: Request) -> None:
    expected = request.app.state.auth_origin or origin_of(str(request.url))
    sources = request.headers.getlist("origin")
    if not sources:
        sources = request.headers.getlist("referer")
        supplied = origin_of(sources[0]) if len(sources) == 1 else None
    else:
        supplied = origin_of(sources[0], origin_only=True) if len(sources) == 1 else None
    if expected is None or supplied != expected:
        raise AuthProblem(403, "CSRF_INVALID", "Request origin or CSRF token is invalid.")


def authenticate_request(request: Request) -> AuthSession | None:
    security = request.app.state.session_security
    claims = security.verify(request.cookies.get(SESSION_COOKIE))
    if claims is None:
        return None
    identity = request.app.state.authentication.current_identity(claims.account_id)
    if identity is None or not security.matches_account(claims, identity.created_at):
        return None
    return AuthSession(identity, claims)


def get_current_user(request: Request) -> AuthSession:
    session = authenticate_request(request)
    if session is None:
        raise AuthProblem(401, "ACCOUNT_UNAVAILABLE", "Authentication required.")
    if request.method not in SAFE_METHODS:
        require_same_origin(request)
        proofs = request.headers.getlist("x-csrf-token")
        if (len(proofs) != 1
                or not request.app.state.session_security.verify_csrf(session.claims, proofs[0])):
            raise AuthProblem(403, "CSRF_INVALID", "Request origin or CSRF token is invalid.")
    return session


CurrentUser = Annotated[AuthSession, Depends(get_current_user)]


def require_roles(*roles: Role):
    def check_role(session: CurrentUser) -> AuthSession:
        if not has_role(session.identity, *roles):
            raise AuthProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        return session

    return check_role
