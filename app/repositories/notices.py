"""Scope notice queries before resolving any resource ID."""

from sqlalchemy import or_, select

from app.models import Notice, UserAccount
from app.repositories.hostel_records import HostelRecords


class NoticeRecords(HostelRecords):
    @staticmethod
    def scope(actor):
        query = select(Notice)
        if actor.role == "warden":
            return query.where(Notice.hostel_code == actor.hostel_code)
        query = query.where(Notice.published_at.is_not(None), Notice.withdrawn_at.is_(None))
        if actor.role == "student":
            return query.where(Notice.hostel_code == actor.hostel_code,
                               or_(Notice.department_code.is_(None), Notice.department_code == actor.department_code))
        if actor.role == "hod":
            audience = select(UserAccount.id).where(
                UserAccount.hostel_code == Notice.hostel_code, UserAccount.department_code == actor.department_code,
                UserAccount.role == "student", UserAccount.is_active.is_(True),
            ).correlate(Notice)
            return query.where(audience.exists(), or_(Notice.department_code.is_(None),
                                                      Notice.department_code == actor.department_code))
        return query

    def notice(self, actor, item_id, *, lock=False):
        query = self.scope(actor).where(Notice.id == item_id)
        return self.session.scalar(query.with_for_update() if lock and self.postgres else query)

    def notices(self, actor, state, before, limit):
        query = self.scope(actor)
        if state == "draft":
            query = query.where(Notice.published_at.is_(None))
        elif state == "published":
            query = query.where(Notice.published_at.is_not(None), Notice.withdrawn_at.is_(None))
        elif state == "withdrawn":
            query = query.where(Notice.withdrawn_at.is_not(None))
        if before is not None:
            query = query.where(Notice.id < before)
        return self.session.scalars(query.order_by(Notice.id.desc()).limit(limit)).all()
