"""Credential checks and current-account lookup independent of HTTP."""

from dataclasses import dataclass
from secrets import token_bytes
from typing import Literal, cast

import bcrypt
from sqlalchemy.orm import Session, sessionmaker

from app.models import UserAccount
from app.repositories.accounts import AccountRepository, IdentifierKind

Role = Literal["student", "warden", "principal", "hod", "admin"]
ROLES = frozenset(("student", "warden", "principal", "hod", "admin"))
INVALID_PASSWORD = b"invalid-input-for-bcrypt"


@dataclass(frozen=True)
class Identity:
    id: int
    role: Role
    hostel_code: str | None
    department_code: str | None
    created_at: str = ""
    full_name: str | None = None
    session_version: int = 0
    admin_scope: bool = False


class AuthenticationService:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions
        self._dummy_hash = bcrypt.hashpw(token_bytes(32), bcrypt.gensalt(rounds=12))

    def _identity(self, account: UserAccount | None) -> Identity | None:
        if account is None or account.is_active is not True or account.role not in ROLES:
            return None
        return Identity(
            account.id, cast(Role, account.role), account.hostel_code, account.department_code,
            account.created_at.isoformat(timespec="microseconds"),
            account.full_name, account.session_version,
        )

    def authenticate(self, kind: IdentifierKind, identifier: str, password: str) -> Identity | None:
        identifier = identifier.strip()
        try:
            encoded = password.encode("utf-8")
        except UnicodeEncodeError:
            encoded = b""

        valid_input = bool(identifier and 1 <= len(encoded) <= 72 and "\x00" not in identifier)
        identity = None
        digest = self._dummy_hash
        if valid_input:
            with self._sessions() as session:
                account = AccountRepository(session).by_identifier(kind, identifier)
                identity = self._identity(account)
                if identity is not None:
                    try:
                        digest = account.password_hash.encode("ascii")
                    except (AttributeError, UnicodeEncodeError):
                        identity = None
        try:
            matched = bcrypt.checkpw(encoded if valid_input else INVALID_PASSWORD, digest)
        except ValueError:
            # Invalid stored hash receives the same public result as all login failures.
            bcrypt.checkpw(INVALID_PASSWORD, self._dummy_hash)
            return None
        return identity if matched else None

    def current_identity(self, account_id: int) -> Identity | None:
        if account_id > 2**31 - 1:
            return None
        with self._sessions() as session:
            return self._identity(AccountRepository(session).by_id(account_id))
