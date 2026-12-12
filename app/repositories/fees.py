"""Queries for immutable annual assessments and simulated payment records."""

from sqlalchemy import and_, case, func, or_, select

from app.models import FeeLedger as Fee, UserAccount
from app.repositories.hostel_records import HostelRecords


class FeeRecords(HostelRecords):
    def student(self, hostel, student_id):
        query = select(UserAccount).where(
            UserAccount.hostel_code == hostel, UserAccount.id == student_id,
            UserAccount.role == "student", UserAccount.is_active.is_(True),
        )
        return self.session.scalar(query.with_for_update() if self.postgres else query)

    def annual(self, student_id, year):
        return self.session.scalar(select(Fee.id).where(
            Fee.entry_kind == "assessment", Fee.student_id == student_id, Fee.academic_year_start == year,
        ))

    @staticmethod
    def scope(actor):
        return Fee.student_id == actor.id if actor.role == "student" else Fee.hostel_code == actor.hostel_code

    def assessment(self, actor, item_id, *, lock=False):
        query = select(Fee).where(Fee.entry_kind == "assessment", Fee.id == item_id, self.scope(actor))
        return self.session.scalar(query.with_for_update() if lock and self.postgres else query)

    @staticmethod
    def payments_total():
        return (select(Fee.assessment_id.label("parent_id"), func.sum(Fee.amount_paise).label("paid"))
                .where(Fee.entry_kind == "payment").group_by(Fee.assessment_id).subquery())

    def assessments(self, actor, year, student_id, before, limit):
        totals = self.payments_total()
        query = (select(Fee, func.coalesce(totals.c.paid, 0)).outerjoin(totals, totals.c.parent_id == Fee.id)
                 .where(Fee.entry_kind == "assessment", self.scope(actor)))
        for column, value in ((Fee.academic_year_start, year), (Fee.student_id, student_id)):
            if value is not None:
                query = query.where(column == value)
        if before is not None:
            query = query.where(Fee.id < before)
        return self.session.execute(query.order_by(Fee.id.desc()).limit(limit)).all()

    def roster(self, hostel, year, search, state, before, limit):
        totals = self.payments_total()
        paid = func.coalesce(totals.c.paid, 0)
        query = (select(UserAccount, Fee, paid).select_from(UserAccount)
                 .outerjoin(Fee, and_(Fee.student_id == UserAccount.id, Fee.hostel_code == hostel,
                                      Fee.academic_year_start == year, Fee.entry_kind == "assessment"))
                 .outerjoin(totals, totals.c.parent_id == Fee.id)
                 .where(UserAccount.hostel_code == hostel, UserAccount.role == "student",
                        UserAccount.is_active.is_(True)))
        if search:
            query = query.where(or_(UserAccount.usn.icontains(search, autoescape=True),
                                    UserAccount.full_name.icontains(search, autoescape=True)))
        conditions = {
            "unassessed": Fee.id.is_(None), "unpaid": and_(Fee.id.is_not(None), paid == 0),
            "partial": and_(paid > 0, paid < Fee.amount_paise), "paid": paid == Fee.amount_paise,
        }
        if state is not None:
            query = query.where(conditions[state])
        if before is not None:
            query = query.where(UserAccount.id < before)
        return self.session.execute(query.order_by(UserAccount.id.desc()).limit(limit)).all()

    def student_counts(self, hostel, year):
        totals = self.payments_total()
        paid = func.coalesce(totals.c.paid, 0)
        status = case((Fee.id.is_(None), "unassessed"), (paid == 0, "unpaid"),
                      (paid < Fee.amount_paise, "partial"), else_="paid")
        rows = self.session.execute(select(status, func.count()).select_from(UserAccount)
            .outerjoin(Fee, and_(Fee.student_id == UserAccount.id, Fee.hostel_code == hostel,
                                Fee.academic_year_start == year, Fee.entry_kind == "assessment"))
            .outerjoin(totals, totals.c.parent_id == Fee.id)
            .where(UserAccount.role == "student", UserAccount.hostel_code == hostel,
                   UserAccount.is_active.is_(True)).group_by(status))
        return dict.fromkeys(("unassessed", "unpaid", "partial", "paid"), 0) | dict(rows.all())

    def summary(self, hostel, year):
        totals = self.payments_total()
        return self.session.execute(
            select(func.coalesce(func.sum(Fee.amount_paise), 0), func.coalesce(func.sum(totals.c.paid), 0))
            .outerjoin(totals, totals.c.parent_id == Fee.id)
            .where(Fee.entry_kind == "assessment", Fee.hostel_code == hostel, Fee.academic_year_start == year)
        ).one()

    @staticmethod
    def children(assessment):
        return select(Fee).where(
            Fee.entry_kind == "payment", Fee.assessment_id == assessment.id,
            Fee.student_id == assessment.student_id, Fee.hostel_code == assessment.hostel_code,
        )

    def paid(self, assessment):
        query = self.children(assessment).with_only_columns(func.coalesce(func.sum(Fee.amount_paise), 0))
        return int(self.session.scalar(query))

    def payments(self, assessment, before, limit):
        query = self.children(assessment)
        if before is not None:
            query = query.where(Fee.id < before)
        return self.session.scalars(query.order_by(Fee.id.desc()).limit(limit)).all()

    def reference(self, reference):
        return self.session.scalar(select(Fee).where(Fee.simulation_ref == reference))
