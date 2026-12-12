"""Read-only aggregations for scoped dashboards."""

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import aliased

from app.core.room_layout import ROOM_POSITIONS, SHARING_CAPACITIES
from app.models import Complaint, FeeLedger, HostelActivity, Notice, Room, UserAccount
from app.repositories.attendance import AttendanceRecords
from app.repositories.fees import FeeRecords


class DashboardRecords:
    def __init__(self, session, actor):
        self.session, self.actor = session, actor

    def account_totals(self):
        counts = {key: 0 for key in ("student", "warden", "principal", "hod", "admin", "active", "inactive", "total")}
        query = select(UserAccount.role, UserAccount.is_active, func.count()).group_by(
            UserAccount.role, UserAccount.is_active)
        for role, active, count in self.session.execute(query):
            counts[role] += count
            counts["active" if active else "inactive"] += count
            counts["total"] += count
        return counts

    def subjects(self):
        query = select(UserAccount.id).where(UserAccount.role == "student", UserAccount.is_active.is_(True))
        if self.actor.role == "student":
            return query.where(UserAccount.id == self.actor.id)
        if self.actor.role == "warden":
            return query.where(UserAccount.hostel_code == self.actor.hostel_code)
        if self.actor.role == "hod":
            return query.where(UserAccount.department_code == self.actor.department_code)
        return query

    def record_scope(self, model):
        if self.actor.role == "warden":
            return model.hostel_code == self.actor.hostel_code
        if self.actor.role == "student":
            return model.student_id == self.actor.id
        if self.actor.role == "hod":
            return model.student_id.in_(self.subjects())
        return True

    def profile(self):
        return self.session.execute(select(
            UserAccount.full_name, UserAccount.usn, UserAccount.preferred_room_type, UserAccount.confirmed_room_type,
            Room.id.label("room_id"), Room.room_number,
            Room.room_type, Room.capacity,
        ).outerjoin(Room, and_(Room.id == UserAccount.room_id, Room.hostel_code == UserAccount.hostel_code))
            .where(UserAccount.id == self.actor.id)).one()

    def student_counts(self):
        rows = self.session.execute(
            select(UserAccount.hostel_code, func.count(), func.count(UserAccount.room_id))
            .where(UserAccount.id.in_(self.subjects())).group_by(UserAccount.hostel_code)
        )
        return {hostel: (count, allocated) for hostel, count, allocated in rows}

    def room_counts(self):
        occupancy = (select(UserAccount.room_id, func.count().label("occupied"))
                     .where(UserAccount.room_id.is_not(None)).group_by(UserAccount.room_id).subquery())
        query = (select(Room.hostel_code, func.count(), func.sum(Room.capacity),
                        func.coalesce(func.sum(occupancy.c.occupied), 0))
                 .outerjoin(occupancy, occupancy.c.room_id == Room.id)
                 .where(Room.room_number.in_(ROOM_POSITIONS), Room.capacity.in_(SHARING_CAPACITIES))
                 .group_by(Room.hostel_code))
        if self.actor.role == "warden":
            query = query.where(Room.hostel_code == self.actor.hostel_code)
        return {hostel: (count, capacity, occupied) for hostel, count, capacity, occupied in self.session.execute(query)}

    def room_occupancy(self, room_id):
        return self.session.scalar(select(func.count()).select_from(UserAccount).where(UserAccount.room_id == room_id))

    def complaint_counts(self):
        rows = self.session.execute(select(Complaint.status, func.count()).where(
            self.record_scope(Complaint),
        ).group_by(Complaint.status))
        return {status: count for status, count in rows}

    def fees(self, year):
        totals = FeeRecords.payments_total()
        fee = FeeLedger
        query = (select(func.count(fee.id), func.coalesce(func.sum(fee.amount_paise), 0),
                        func.coalesce(func.sum(totals.c.paid), 0))
                 .select_from(fee).outerjoin(totals, totals.c.parent_id == fee.id)
                 .where(fee.entry_kind == "assessment", fee.academic_year_start == year, self.record_scope(fee)))
        count, assessed, paid = self.session.execute(query).one()
        return {"assessment_count": count, "assessed_paise": int(assessed), "paid_paise": int(paid),
                "outstanding_paise": int(assessed - paid)}

    def attendance_history(self):
        activity = HostelActivity
        effect = AttendanceRecords.effective_effect()
        marked = func.sum(case((func.coalesce(effect, "") != "void", 1), else_=0))
        effective = self.session.scalar(select(func.coalesce(marked, 0)).where(
            activity.kind == "attendance", self.record_scope(activity),
        ))
        return int(effective)

    def latest_session(self, hostel, now):
        activity = HostelActivity
        # Prefer a still-open session, then take the newest by opening time and ID.
        active = and_(activity.closed_at.is_(None), activity.closes_at > now)
        return self.session.scalar(select(activity).where(
            activity.kind == "session", activity.hostel_code == hostel, activity.opened_at <= now,
        ).order_by(case((active, 0), else_=1), activity.opened_at.desc(), activity.id.desc()).limit(1))

    def present(self, session_id):
        activity = HostelActivity
        effect = AttendanceRecords.effective_effect()
        return self.session.scalar(select(func.count()).select_from(activity)
            .join(UserAccount, and_(UserAccount.id == activity.student_id, UserAccount.hostel_code == activity.hostel_code))
            .where(activity.kind == "attendance", activity.session_id == session_id,
                   activity.student_id.in_(self.subjects()), func.coalesce(effect, "") != "void"))

    def visitors(self):
        visit, correction = HostelActivity, aliased(HostelActivity)
        corrected = select(correction.id).where(correction.kind == "visit_checkout_correction",
                                                correction.visit_id == visit.id).exists()
        query = select(func.count(), func.coalesce(func.sum(case((
            and_(visit.exit_at.is_(None), ~corrected), 1,
        ), else_=0)), 0)).where(visit.kind == "visit")
        if self.actor.role == "warden":
            query = query.where(visit.hostel_code == self.actor.hostel_code)
        total, active = self.session.execute(query).one()
        return {"recorded_visits": total, "active_visitors": active}

    def departments(self):
        return dict(self.session.execute(select(UserAccount.department_code, func.count())
                    .where(UserAccount.id.in_(self.subjects())).group_by(UserAccount.department_code)).all())

    def notices(self):
        query = select(Notice.id, Notice.title, Notice.language, Notice.published_at, Notice.withdrawn_at)
        if self.actor.hostel_code:
            query = query.where(Notice.hostel_code == self.actor.hostel_code)
        if self.actor.role in {"principal", "admin"}:
            query = query.where(Notice.published_at.is_not(None), Notice.withdrawn_at.is_(None))
        if self.actor.role == "student":
            query = query.where(Notice.published_at.is_not(None), Notice.withdrawn_at.is_(None),
                                or_(Notice.department_code.is_(None), Notice.department_code == self.actor.department_code))
        return [dict(row) for row in self.session.execute(query.order_by(Notice.id.desc()).limit(5)).mappings()]
