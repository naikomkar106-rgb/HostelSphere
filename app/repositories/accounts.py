"""Account queries for authentication. Callers manage the session lifetime."""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.models import UserAccount

IdentifierKind = Literal["usn", "staff_id"]


class AccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def by_identifier(self, kind: IdentifierKind, identifier: str) -> UserAccount | None:
        if kind == "usn":
            predicate = (UserAccount.usn == identifier) & (UserAccount.role == "student")
        else:
            predicate = (UserAccount.staff_id == identifier) & (
                UserAccount.role.in_(("warden", "principal", "hod"))
            )
        return self._session.scalar(select(UserAccount).where(predicate))

    def by_id(self, account_id: int) -> UserAccount | None:
        return self._session.scalar(
            select(UserAccount).where(UserAccount.id == account_id).options(
                load_only(UserAccount.id, UserAccount.created_at, UserAccount.role, UserAccount.hostel_code,
                          UserAccount.department_code, UserAccount.is_active, UserAccount.full_name, raiseload=True)
            )
        )
