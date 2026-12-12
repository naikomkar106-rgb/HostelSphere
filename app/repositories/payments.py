"""Owner-scoped checkout persistence."""
from sqlalchemy import func, select, update

from app.models import FeeLedger, PaymentOrder, UserAccount
from app.repositories.fees import FeeRecords


class PaymentRecords(FeeRecords):
    def order(self, owner_id, reference, *, lock=False):
        query = select(PaymentOrder).where(PaymentOrder.student_id == owner_id, PaymentOrder.reference == reference)
        return self.session.scalar(query.with_for_update() if lock and self.postgres else query)

    def active_orders(self, owner_id, now):
        self.session.execute(update(PaymentOrder).where(
            PaymentOrder.student_id == owner_id, PaymentOrder.status == "pending", PaymentOrder.expires_at <= now,
        ).values(status="expired"))
        return self.session.scalar(select(func.count()).select_from(PaymentOrder).where(
            PaymentOrder.student_id == owner_id, PaymentOrder.status == "pending",
        ))

    def receipt_rows(self, actor, payment_id):
        payment = self.session.scalar(select(FeeLedger).where(
            FeeLedger.id == payment_id, FeeLedger.entry_kind == "payment", self.scope(actor),
        ))
        if payment is None:
            return None
        assessment = self.assessment(actor, payment.assessment_id)
        if not assessment:
            return None
        order = self.session.scalar(select(PaymentOrder).where(PaymentOrder.payment_id == payment.id))
        student = self.session.get(UserAccount, payment.student_id)
        paid = self.session.scalar(self.children(assessment).where(FeeLedger.id <= payment.id)
                                   .with_only_columns(func.coalesce(func.sum(FeeLedger.amount_paise), 0)))
        return payment, assessment, order, student, int(paid)
