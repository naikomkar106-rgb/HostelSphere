"""Local identity matching for public notice instructions."""

from sqlalchemy import func, literal, or_, select

from app.models import UserAccount


class NoticePrivacy:
    def __init__(self, sessions):
        self.sessions = sessions

    def contains_account_details(self, instruction):
        def contains(column, minimum):
            escaped = func.replace(func.replace(func.replace(func.lower(func.trim(column)), "!", "!!"), "%", "!%"), "_", "!_")
            return (func.length(func.trim(column)) >= minimum) & literal(instruction).contains(escaped, escape="!")

        query = select(UserAccount.id).where(or_(
            contains(UserAccount.full_name, 4), contains(UserAccount.usn, 4),
            contains(UserAccount.staff_id, 4), contains(UserAccount.email, 5),
        )).limit(1)
        with self.sessions() as db:
            return db.scalar(query) is not None
