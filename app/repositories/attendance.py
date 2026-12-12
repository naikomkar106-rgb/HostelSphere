"""Scoped attendance reads, roster projections and locked event lookups."""

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import aliased

from app.models import HostelActivity, UserAccount
from app.repositories.hostel_records import HostelRecords

Activity = HostelActivity


class AttendanceRecords(HostelRecords):
    def department_hostels(self, department):
        return self.session.scalars(select(UserAccount.hostel_code).where(
            UserAccount.role == "student", UserAccount.is_active.is_(True),
            UserAccount.department_code == department,
        ).distinct()).all()

    def overlapping(self, hostel, start, end):
        return self.session.scalar(select(Activity.id).where(
            Activity.hostel_code == hostel, Activity.kind == "session",
            Activity.opened_at < end, Activity.closes_at > start,
            or_(Activity.closed_at.is_(None), Activity.closed_at > start),
        ).limit(1)) is not None

    @staticmethod
    def eligible(actor):
        query = select(UserAccount.id, UserAccount.usn, UserAccount.full_name, UserAccount.hostel_code).where(
            UserAccount.role == "student", UserAccount.is_active.is_(True),
        )
        if actor.role == "student":
            return query.where(UserAccount.id == actor.id)
        if actor.role == "hod":
            return query.where(UserAccount.department_code == actor.department_code)
        if actor.role == "warden":
            return query.where(UserAccount.hostel_code == actor.hostel_code)
        return query

    def recent_dates(self, actor):
        eligible = self.eligible(actor).subquery()
        return self.session.scalars(select(Activity.opened_at).where(
            Activity.kind == "session", Activity.hostel_code.in_(select(eligible.c.hostel_code).distinct()),
        ).order_by(Activity.opened_at.desc()).limit(100)).all()

    def day(self, actor, start, end, now):
        people = self.eligible(actor).subquery()
        sessions = self.session.scalars(select(Activity).where(
            Activity.kind == "session", Activity.hostel_code.in_(select(people.c.hostel_code).distinct()),
            Activity.opened_at < end, Activity.closes_at > start,
            or_(Activity.closed_at.is_(None), Activity.closed_at > start),
        )).all()
        opportunities = {}
        for session in sessions:
            still_open = session.closed_at is None and session.closes_at > now
            opportunities[session.hostel_code] = opportunities.get(session.hostel_code, False) or still_open
        marks = dict(self.session.execute(select(Activity.student_id, func.max(Activity.recorded_at))
            .join(people, and_(people.c.id == Activity.student_id, people.c.hostel_code == Activity.hostel_code))
            .where(Activity.kind == "attendance", Activity.recorded_at >= start, Activity.recorded_at < end,
                   func.coalesce(self.effective_effect(), "") != "void").group_by(Activity.student_id)).all())
        rows = []
        for student in self.session.execute(select(people).order_by(people.c.usn)):
            mark = marks.get(student.id)
            state = ("present" if mark else "unrecorded" if student.hostel_code not in opportunities
                     else "pending" if opportunities[student.hostel_code] else "absent")
            rows.append(dict(student_id=student.id, full_name=student.full_name, usn=student.usn,
                             hostel=student.hostel_code, status=state, recorded_at=mark))
        return rows

    def event(self, hostel, item_id, kind, *, lock=False):
        query = select(Activity).where(
            Activity.id == item_id, Activity.hostel_code == hostel, Activity.kind == kind,
        )
        if lock and self.postgres:
            query = query.with_for_update()
        return self.session.scalar(query)

    def sessions_page(self, hostel, now, state, before, limit):
        query = select(Activity).where(Activity.hostel_code == hostel, Activity.kind == "session")
        if state == "open":
            query = query.where(Activity.closed_at.is_(None), Activity.opened_at <= now, Activity.closes_at > now)
        elif state == "closed":
            query = query.where(or_(Activity.closed_at.is_not(None), Activity.closes_at <= now))
        if before is not None:
            query = query.where(Activity.id < before)
        return self.session.scalars(query.order_by(Activity.id.desc()).limit(limit)).all()

    def latest_center(self, hostel):
        return self.session.execute(select(Activity.geofence_latitude, Activity.geofence_longitude,
                                           Activity.geofence_radius_m).where(
            Activity.hostel_code == hostel, Activity.kind == "session",
            Activity.geofence_latitude.is_not(None), Activity.geofence_longitude.is_not(None),
        ).order_by(Activity.id.desc()).limit(1)).one_or_none()

    def checkin(self, hostel, session_id, student_id):
        return self.session.scalar(select(Activity.id).where(
            Activity.kind == "attendance", Activity.hostel_code == hostel,
            Activity.session_id == session_id, Activity.student_id == student_id,
        ))

    @staticmethod
    def effective_effect():
        correction = aliased(Activity)
        return (select(correction.correction_effect)
                .where(correction.kind == "correction", correction.attendance_id == Activity.id,
                       correction.hostel_code == Activity.hostel_code)
                .order_by(correction.id.desc()).limit(1).correlate(Activity).scalar_subquery())

    def latest_effect(self, item):
        return self.session.scalar(select(Activity.correction_effect).where(
            Activity.kind == "correction", Activity.attendance_id == item.id,
            Activity.hostel_code == item.hostel_code,
        ).order_by(Activity.id.desc()).limit(1))

    def history(self, actor, session_id, before, limit):
        query = (select(Activity, self.effective_effect(), UserAccount.usn, UserAccount.full_name)
                 .select_from(Activity).outerjoin(UserAccount, and_(
                     UserAccount.id == Activity.student_id, UserAccount.hostel_code == Activity.hostel_code,
                     UserAccount.role == "student",
                 )).where(Activity.kind == "attendance"))
        if actor.role == "student":
            query = query.where(Activity.student_id == actor.id)
        elif actor.role == "warden":
            query = query.where(Activity.hostel_code == actor.hostel_code)
        elif actor.role == "hod":
            query = query.where(UserAccount.department_code == actor.department_code)
        if session_id is not None:
            query = query.where(Activity.session_id == session_id)
        if before is not None:
            query = query.where(Activity.id < before)
        return self.session.execute(query.order_by(Activity.id.desc()).limit(limit)).all()

    def corrections(self, hostel, item_ids):
        if not item_ids:
            return []
        return self.session.scalars(select(Activity).where(
            Activity.kind == "correction", Activity.hostel_code == hostel,
            Activity.attendance_id.in_(item_ids),
        ).order_by(Activity.id)).all()

    def roster(self, hostel, session_id):
        query = (select(UserAccount.id, UserAccount.usn, UserAccount.full_name, Activity.id.label("attendance_id"),
                        self.effective_effect(), Activity.recorded_at).select_from(UserAccount).outerjoin(Activity, and_(
                            Activity.kind == "attendance", Activity.hostel_code == hostel,
                            Activity.session_id == session_id, Activity.student_id == UserAccount.id,
                        )).where(UserAccount.role == "student", UserAccount.hostel_code == hostel,
                                 UserAccount.is_active.is_(True)).order_by(UserAccount.usn, UserAccount.id))
        return self.session.execute(query).all()
