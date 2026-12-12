"""Hostel-scoped complaint and visitor queries."""

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import aliased

from app.models import Complaint, HostelActivity, Room, UserAccount
from app.repositories.accounts import AccountRepository


class HostelRecords:
    def __init__(self, session):
        self.session = session
        self.postgres = session.get_bind().dialect.name == "postgresql"

    def permitted_actor(self, actor):
        return AccountRepository(self.session).permitted_actor(actor, lock=True)

    def save(self, entity):
        self.session.add(entity)
        self.session.flush()
        return entity

    def complaint_query(self, actor):
        query = select(Complaint).where(Complaint.hostel_code == actor.hostel_code)
        if actor.role == "student":
            # Ownership survives a hostel transfer; wardens are scoped to the recorded hostel.
            query = select(Complaint).where(Complaint.student_id == actor.id)
        return query

    def complaint(self, actor, item_id, *, lock=False):
        query = self.complaint_query(actor).where(Complaint.id == item_id)
        if lock and self.postgres:
            query = query.with_for_update()
        return self.session.scalar(query)

    def complaints(self, actor, filters, before, limit):
        query = self.complaint_query(actor)
        for column, value in filters:
            if value is not None:
                query = query.where(column == value)
        if before is not None:
            query = query.where(Complaint.id < before)
        return self.session.scalars(query.order_by(Complaint.id.desc()).limit(limit)).all()

    def complaint_students(self, hostel, student_ids):
        statement = (select(UserAccount.id, UserAccount.full_name, UserAccount.usn, Room.room_number)
                     .outerjoin(Room, and_(UserAccount.room_id == Room.id, Room.hostel_code == hostel))
                     .where(UserAccount.id.in_(student_ids), UserAccount.hostel_code == hostel,
                            UserAccount.role == "student"))
        return {row.id: {"student_name": row.full_name, "student_usn": row.usn, "student_room": row.room_number}
                for row in self.session.execute(statement)}

    def host(self, hostel, student_id):
        query = select(UserAccount.id).where(
            UserAccount.id == student_id, UserAccount.hostel_code == hostel,
            UserAccount.role == "student", UserAccount.is_active.is_(True),
        )
        if self.postgres:
            query = query.with_for_update()
        return self.session.scalar(query)

    def visit(self, hostel, item_id, *, lock=False):
        query = select(HostelActivity).where(
            HostelActivity.id == item_id, HostelActivity.kind == "visit",
            HostelActivity.hostel_code == hostel,
        )
        if lock and self.postgres:
            query = query.with_for_update()
        return self.session.scalar(query)

    def correction(self, visit):
        return self.session.scalar(select(HostelActivity).where(
            HostelActivity.visit_id == visit.id,
            HostelActivity.hostel_code == visit.hostel_code,
            HostelActivity.kind == "visit_checkout_correction",
        ))

    def visit_rows(self, hostel, *, before=None, limit=20, state=None, search=None, item_id=None):
        visit, correction = HostelActivity, aliased(HostelActivity)
        effective_exit = func.coalesce(correction.exit_at, visit.exit_at)
        query = (select(visit, correction, UserAccount.usn, UserAccount.full_name, Room.room_number).select_from(visit)
                 .outerjoin(correction, and_(
                     correction.visit_id == visit.id, correction.kind == "visit_checkout_correction",
                     correction.hostel_code == visit.hostel_code,
                 ))
                 .outerjoin(UserAccount, and_(
                     UserAccount.id == visit.student_id, UserAccount.role == "student",
                     UserAccount.hostel_code == hostel,
                 ))
                 .outerjoin(Room, and_(Room.id == UserAccount.room_id, Room.hostel_code == hostel))
                 .where(visit.hostel_code == hostel, visit.kind == "visit"))
        if before is not None:
            query = query.where(visit.id < before)
        if item_id is not None:
            query = query.where(visit.id == item_id)
        if state == "open":
            query = query.where(effective_exit.is_(None))
        elif state == "closed":
            query = query.where(effective_exit.is_not(None))
        if search:
            query = query.where(or_(visit.visitor_name.icontains(search, autoescape=True),
                                    UserAccount.usn.icontains(search, autoescape=True)))
        return self.session.execute(query.order_by(visit.id.desc()).limit(limit)).all()
