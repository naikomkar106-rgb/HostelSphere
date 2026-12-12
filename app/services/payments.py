"""One transactional sandbox engine for QR and same-device checkout."""
from datetime import timedelta
from uuid import uuid4

from app.core.auth_security import LoginRateLimiter
from app.core.institution import INDIA, scope_label
from app.core.qr import qr_image
from app.core.receipt_pdf import ReceiptRenderError, render_receipt
from app.models import FeeLedger, PaymentOrder
from app.models.base import utc_now
from app.repositories.payments import PaymentRecords
from app.services.fees import FeeService
from app.services.hostel_operations import OperationProblem

ORDER_TTL = timedelta(minutes=10)


class PaymentService(FeeService):
    records_type = PaymentRecords

    def __init__(self, sessions, key, origin, *, clock=utc_now):
        super().__init__(sessions, key, clock=clock)
        self.origin = origin
        self.creation_limits = LoginRateLimiter(limit=20)

    def create_order(self, actor, assessment_id, amount, method, local_origin):
        self.hostel(actor, "student")
        if self.creation_limits.retry_after(str(actor.id)) is not None:
            raise OperationProblem(429, "CHECKOUT_RATE_LIMITED", "Too many new checkouts. Wait a minute and try again.")
        def operation(records):
            assessment = self._assessment(records, actor, assessment_id, lock=True)
            self._amount(assessment, records.paid(assessment), amount)
            now = self.clock()
            if records.active_orders(actor.id, now) >= 10:
                raise OperationProblem(429, "TOO_MANY_ORDERS", "Finish or cancel an existing checkout first.")
            order = records.save(PaymentOrder(
                reference=uuid4().hex, student_id=actor.id, hostel_code=assessment.hostel_code,
                assessment_id=assessment.id, academic_year_start=assessment.academic_year_start,
                amount_paise=amount, method=method, status="pending", created_at=now, expires_at=now + ORDER_TTL,
            ))
            return self._view(order, assessment, records.paid(assessment))
        data = self.write(actor, operation)
        if method == "qr":
            data["qr_image"] = qr_image((self.origin or local_origin) + data["checkout_path"])
        return data

    def _view(self, order, assessment, paid):
        status = order.status
        if status == "pending" and self.clock() >= order.expires_at:
            status = "expired"
        return {"reference": order.reference, "status": status, "amount_paise": order.amount_paise,
                "hostel": scope_label(order.hostel_code), "method": order.method,
                "academic_year_start": order.academic_year_start, "expires_at": order.expires_at,
                "checkout_path": "/pay/checkout/" + order.reference,
                "qr_path": "/pay/qr/" + order.reference,
                "failure_code": order.failure_code, "payment_id": order.payment_id,
                "balance_paise": assessment.amount_paise - paid}

    def _order(self, records, actor, reference, *, lock=False):
        row = records.order(actor.id, reference, lock=lock)
        if row is None:
            raise OperationProblem(404, "ORDER_NOT_FOUND", "This checkout is unavailable for this account.")
        return row

    def status(self, actor, reference):
        self.hostel(actor, "student")
        with self.sessions() as db:
            records = self.records_type(db)
            order = self._order(records, actor, reference)
            assessment = self._assessment(records, actor, order.assessment_id)
            data = self._view(order, assessment, records.paid(assessment))
            if order.payment_id is not None:
                receipt = self._receipt(records, actor, order.payment_id)
                data["receipt"] = receipt
            return data

    def authorize(self, actor, reference, action):
        self.hostel(actor, "student")
        def operation(records):
            order = self._order(records, actor, reference, lock=True)
            assessment = self._assessment(records, actor, order.assessment_id, lock=True)
            paid = records.paid(assessment)
            if order.status != "pending":
                return
            if self.clock() >= order.expires_at:
                order.status = "expired"
            elif action == "expire":
                return
            elif action == "cancel":
                order.status = "cancelled"
            elif action == "simulate_decline":
                order.status, order.failure_code = "failed", "DEMO_DECLINED"
            elif (order.amount_paise > assessment.amount_paise - paid
                  or (assessment.academic_year_start, assessment.hostel_code) !=
                     (order.academic_year_start, order.hostel_code)):
                order.status, order.failure_code = "failed", "BALANCE_CHANGED"
            elif action == "authorize":
                order.status = "processing"
                payment = records.save(FeeLedger(
                    entry_kind="payment", student_id=actor.id, hostel_code=assessment.hostel_code,
                    assessment_id=assessment.id, amount_paise=order.amount_paise,
                    simulation_ref=order.reference, created_at=self.clock(),
                ))
                order.payment_id, order.status = payment.id, "successful"
            else:
                raise OperationProblem(422, "INVALID_ACTION", "Choose a valid checkout action.")
        self.write(actor, operation)
        return self.status(actor, reference)

    @staticmethod
    def _receipt(records, actor, payment_id):
        rows = records.receipt_rows(actor, payment_id)
        if rows is None:
            raise OperationProblem(404, "RECEIPT_NOT_FOUND", "Receipt not found.")
        payment, assessment, order, student, paid = rows
        local = payment.created_at.astimezone(INDIA)
        return {"number": f"HS-{payment.id:08d}", "transaction": payment.simulation_ref,
                "student": student.full_name or "Student", "usn": student.usn,
                "department": scope_label(student.department_code), "hostel": scope_label(payment.hostel_code),
                "year": f"{assessment.academic_year_start}–{assessment.academic_year_start + 1}",
                "date": local.strftime("%d %b %Y"), "time": local.strftime("%I:%M %p"),
                "method": {"qr": "QR Scan & Pay", "demo_upi": "Demo UPI"}.get(order.method if order else None, "Legacy sandbox"),
                "assessed": assessment.amount_paise, "amount": payment.amount_paise, "paid": paid,
                "balance": assessment.amount_paise - paid}

    def receipt(self, actor, payment_id):
        self.hostel(actor, "student", "warden")
        with self.sessions() as db:
            return self._receipt(self.records_type(db), actor, payment_id)


def receipt_pdf(data):
    def money(paise):
        return f"INR {paise // 100:,}.{paise % 100:02d}"

    fields = {
        "Receipt number": data["number"], "Student": data["student"], "USN": data["usn"],
        "Department": data["department"], "Hostel": data["hostel"], "Academic year": data["year"],
        "Annual fee": money(data["assessed"]), "Payment amount": money(data["amount"]),
        "Total paid at transaction": money(data["paid"]), "Outstanding at transaction": money(data["balance"]),
        "Method": data["method"], "Transaction": data["transaction"],
        "Date and time (IST)": data["date"] + " " + data["time"], "Status": "Successful",
    }
    lines = ["HostelSphere Pay", "",
             "DEMONSTRATION RECEIPT — SIMULATED PAYMENT — NO REAL MONEY TRANSFERRED.", ""]
    lines.extend(f"{label}: {value or '—'}" for label, value in fields.items())
    try:
        return render_receipt(lines)
    except ReceiptRenderError:
        raise OperationProblem(503, "RECEIPT_UNAVAILABLE", "Receipt download is temporarily unavailable.") from None
