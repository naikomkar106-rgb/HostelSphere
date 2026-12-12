"""Account administration queries and transactional locks."""

from sqlalchemy import and_, case, func, inspect, or_, select

from app.core.institution import DEPARTMENTS, HOSTELS
from sqlalchemy.orm import Session

from app.models import AccountAudit, UserAccount


class AccountManagementRecords:
    def __init__(self, db: Session):
        self.db = db
        self.postgres = db.get_bind().dialect.name == "postgresql"

    def lock_changes(self):
        if self.postgres:
            self.db.execute(select(func.pg_advisory_xact_lock(727_913_005)))
        else:
            self.db.connection().exec_driver_sql("BEGIN IMMEDIATE")

    def account(self, account_id, *, lock=False):
        query = select(UserAccount).where(UserAccount.id == account_id)
        if lock and self.postgres:
            query = query.with_for_update()
        return self.db.scalar(query)

    def search(self, search, filters, after, limit):
        user = UserAccount
        query = select(user)
        for name, value in filters.items():
            if value is not None:
                query = query.where(getattr(user, name) == value)
        if not search:
            return self.db.scalars(query.where(user.id > after).order_by(user.id).limit(limit)).all()
        identifiers = (user.email, user.usn, user.staff_id)
        names = identifiers + (user.full_name, user.role, user.hostel_code, user.department_code)
        term = search.casefold()
        matching_hostels = [code for code, label in HOSTELS.items() if term in label.casefold()]
        matching_departments = [code for code, label in DEPARTMENTS.items() if term in label.casefold()]
        exact = or_(*(func.lower(column) == term for column in identifiers))
        prefix = or_(*(column.istartswith(search, autoescape=True) for column in names))
        rank = case((exact, 0), (prefix, 1), else_=2)
        query = query.where(or_(*(column.icontains(search, autoescape=True) for column in names),
                                user.hostel_code.in_(matching_hostels), user.department_code.in_(matching_departments)))
        if after:
            prior = self.db.scalar(select(rank).where(user.id == after))
            if prior is not None:
                query = query.where(or_(rank > prior, and_(rank == prior, user.id > after)))
        return self.db.scalars(query.order_by(rank, user.id).limit(limit)).all()

    def active_admin_count(self):
        return self.db.scalar(select(func.count()).select_from(UserAccount).where(
            UserAccount.role == "admin", UserAccount.is_active.is_(True),
        ))

    def bootstrap_exists(self):
        return bool(self.db.scalar(select(UserAccount.id).where(UserAccount.role == "admin").limit(1))
                    or self.db.scalar(select(AccountAudit.id).where(AccountAudit.action == "bootstrap").limit(1)))

    def identifier_taken(self, value, except_id=None):
        query = select(UserAccount.id).where(or_(
            func.lower(UserAccount.usn) == value.lower(),
            func.lower(UserAccount.staff_id) == value.lower(),
        ))
        if except_id is not None:
            query = query.where(UserAccount.id != except_id)
        return self.db.scalar(query.limit(1)) is not None

    def has_history(self, target):
        if target.room_id is not None or target.confirmed_room_type is not None:
            return True
        tables = inspect(UserAccount).local_table.metadata.tables
        for table in tables.values():
            if table.name == "account_audits":
                continue
            refs = [column == target.id for column in table.c
                    if any(key.target_fullname == "users.id" for key in column.foreign_keys)]
            if refs and self.db.execute(select(1).select_from(table).where(or_(*refs)).limit(1)).first():
                return True
        return False

    def save(self, entity):
        self.db.add(entity)
        self.db.flush()
        return entity

    def audit(self, actor_id, target_id, action, details):
        self.db.add(AccountAudit(actor_id=actor_id, target_id=target_id, action=action, details=details))
