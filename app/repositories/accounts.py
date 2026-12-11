"""Account queries for authentication. Callers manage the session lifetime."""

from typing import Literal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, load_only

from app.models import UserAccount

IdentifierKind = Literal["usn", "staff_id", "admin"]


class AccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def by_identifier(self, kind: IdentifierKind, identifier: str) -> UserAccount | None:
        roles = {"usn": ("student",), "staff_id": ("warden", "principal", "hod"), "admin": ("admin",)}
        column = UserAccount.usn if kind == "usn" else UserAccount.staff_id
        rows = self._session.scalars(select(UserAccount).where(
            UserAccount.role.in_(roles[kind]), or_(column == identifier, UserAccount.email == identifier.lower()),
        ).limit(2)).all()
        return rows[0] if len(rows) == 1 else None

    def permitted_actor(self, actor, *, lock=False):
        role = "admin" if actor.admin_scope else actor.role
        if actor.admin_scope and not actor.hostel_code:
            return False
        query = select(UserAccount.id).where(
            UserAccount.id == actor.id, UserAccount.role == role,
            UserAccount.hostel_code == (None if actor.admin_scope else actor.hostel_code),
            UserAccount.department_code == actor.department_code, UserAccount.is_active.is_(True),
            UserAccount.session_version == actor.session_version,
        )
        if lock and self._session.get_bind().dialect.name == "postgresql":
            query = query.with_for_update()
        return self._session.scalar(query) is not None

    def by_id(self, account_id: int) -> UserAccount | None:
        return self._session.scalar(
            select(UserAccount).where(UserAccount.id == account_id).options(
                load_only(UserAccount.id, UserAccount.created_at, UserAccount.role, UserAccount.hostel_code,
                          UserAccount.department_code, UserAccount.is_active, UserAccount.full_name,
                          UserAccount.session_version, raiseload=True)
            )
        )
