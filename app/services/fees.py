"""Fixed annual fees and app-local payment simulation."""

from datetime import timedelta
from hmac import digest
from uuid import uuid4

import jwt
from sqlalchemy.exc import IntegrityError

from app.core.qr import qr_image
from app.models import FeeLedger
from app.models.base import utc_now
from app.repositories.fees import FeeRecords
from app.services.hostel_operations import HostelOperations, OperationProblem

RATES = {"attached": 8_000_000, "non_attached": 7_000_000}
SIMULATOR = "hostelsphere-fee-simulation/v1"
INTENT_TTL = timedelta(minutes=5)


def assessment_view(row, paid, *, warden=False):
    data = {"id": row.id, "academic_year_start": row.academic_year_start, "room_type": row.assessed_room_type,
            "amount_paise": row.amount_paise, "paid_paise": int(paid), "balance_paise": row.amount_paise - int(paid)}
    if warden:
        data["student_id"] = row.student_id
    return data


def payment_view(row):
    return {"id": row.id, "assessment_id": row.assessment_id, "amount_paise": row.amount_paise,
            "simulation_ref": row.simulation_ref, "created_at": row.created_at, "simulated": True}


class FeeService(HostelOperations):
    records_type = FeeRecords

    def __init__(self, sessions, key, *, clock=utc_now):
        super().__init__(sessions, key, b"fee-cursor/v1")
        self.intent_key = digest(key, SIMULATOR.encode("ascii"), "sha256")
        self.clock = clock

    def list(self, actor, year, student_id, roster, search, state, limit, cursor):
        self.hostel(actor, "student", "warden")
        warden = actor.role == "warden"
        if (roster or student_id is not None or state is not None or search) and not warden:
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        if (roster and (year is None or student_id is not None)) or (not roster and (search or state is not None)):
            raise OperationProblem(422, "INVALID_INPUT", "Roster mode requires an academic year and uses roster search filters.")
        search_key = digest(self.key, search.encode("utf-8"), "sha256").hex() if search else None
        scope = [actor.id, actor.role, actor.hostel_code, year, student_id, roster, search_key, state, limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            records = self.records_type(db)
            if not roster:
                rows = records.assessments(actor, year, student_id, before, limit + 1)
                return self.page_result([assessment_view(row, paid, warden=warden) for row, paid in rows], limit, scope)
            rows = records.roster(actor.hostel_code, year, search, state, before, limit + 1)
            items = [{"id": person.id, "usn": person.usn, "full_name": person.full_name,
                      "confirmed_room_type": person.confirmed_room_type,
                      "assessment": assessment_view(row, paid, warden=True) if row else None}
                     for person, row, paid in rows]
            assessed, paid = map(int, records.summary(actor.hostel_code, year))
            return self.page_result(items, limit, scope) | {"summary": {
                "amount_paise": assessed, "paid_paise": paid, "balance_paise": assessed - paid,
                "students": records.student_counts(actor.hostel_code, year),
            }}

    def assess(self, actor, student_id, year):
        hostel = self.hostel(actor, "warden")

        def operation(records):
            student = records.student(hostel, student_id)
            if student is None:
                raise OperationProblem(404, "STUDENT_NOT_FOUND", "No eligible student matches this ID.")
            if records.annual(student_id, year) is not None:
                raise OperationProblem(409, "ASSESSMENT_EXISTS", "This student already has an assessment for that year.")
            kind = student.confirmed_room_type
            if kind not in RATES:
                raise OperationProblem(409, "ROOM_TYPE_UNCONFIRMED", "Confirm the bathroom type before assessment.")
            row = records.save(FeeLedger(entry_kind="assessment", student_id=student.id, hostel_code=hostel,
                                         academic_year_start=year, assessed_room_type=kind, amount_paise=RATES[kind]))
            return assessment_view(row, 0, warden=True)

        return self.write(actor, operation)

    def _assessment(self, records, actor, item_id, *, lock=False):
        row = records.assessment(actor, item_id, lock=lock)
        if row is None:
            raise OperationProblem(404, "ASSESSMENT_NOT_FOUND", "Assessment not found.")
        return row

    def history(self, actor, item_id, limit, cursor):
        self.hostel(actor, "student", "warden")
        scope = [actor.id, actor.role, actor.hostel_code, item_id, limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            records = self.records_type(db)
            row = self._assessment(records, actor, item_id)
            payments = records.payments(row, before, limit + 1)
            return self.page_result([payment_view(payment) for payment in payments], limit, scope)

    @staticmethod
    def _amount(row, paid, amount):
        if type(amount) is not int or amount <= 0:
            raise OperationProblem(422, "INVALID_INPUT", "Enter a positive whole number of paise.")
        if amount > row.amount_paise - paid:
            raise OperationProblem(409, "OVERPAYMENT", "The amount exceeds the outstanding balance.")

    def intent(self, actor, item_id, amount):
        self.hostel(actor, "student")
        with self.sessions() as db:
            records = self.records_type(db)
            row = self._assessment(records, actor, item_id)
            self._amount(row, records.paid(row), amount)
        expires_at = (self.clock() + INTENT_TTL).replace(microsecond=0)
        ref = uuid4().hex
        token = jwt.encode({"ctx": SIMULATOR, "student": actor.id, "assessment": item_id,
                            "paise": amount, "ref": ref, "exp": int(expires_at.timestamp())},
                           self.intent_key, algorithm="HS256")
        payload = f"HOSTELSPHERE SIMULATED UPI | INR PAISE {amount} | REF {ref} | TRAINING ONLY"
        try:
            image = qr_image(payload)
        except ModuleNotFoundError:
            raise OperationProblem(503, "QR_RENDER_UNAVAILABLE", "QR generation is not installed.") from None
        return {"simulation_token": token, "amount_paise": amount, "expires_at": expires_at,
                "simulated": True, "qr_payload": payload, "qr_image": image}

    def _intent_claims(self, actor, item_id, token):
        try:
            claims = jwt.decode(token, self.intent_key, algorithms=["HS256"],
                                options={"require": ["ctx", "student", "assessment", "paise", "ref", "exp"],
                                         "verify_exp": False})
            ref = claims["ref"]
            if (claims["ctx"] != SIMULATOR or claims["student"] != actor.id or claims["assessment"] != item_id
                    or type(claims["paise"]) is not int or claims["paise"] <= 0 or type(claims["exp"]) is not int
                    or not isinstance(ref, str) or len(ref) != 32 or any(ch not in "0123456789abcdef" for ch in ref)):
                raise ValueError
            return claims
        except (jwt.InvalidTokenError, ValueError, TypeError):
            raise OperationProblem(422, "SIMULATION_INVALID", "Invalid simulated payment intent.") from None

    @staticmethod
    def _check_reference(existing, row, amount):
        if (existing.entry_kind, existing.assessment_id, existing.student_id, existing.hostel_code, existing.amount_paise) != (
                "payment", row.id, row.student_id, row.hostel_code, amount):
            raise OperationProblem(409, "SIMULATION_REF_CONFLICT", "The simulated reference is already in use.")
        return payment_view(existing), False

    def confirm(self, actor, item_id, token, confirmed):
        self.hostel(actor, "student")
        if confirmed is not True:
            raise OperationProblem(422, "APPROVAL_REQUIRED", "Confirm the simulated payment explicitly.")
        claims = self._intent_claims(actor, item_id, token)
        reference, amount = claims["ref"], claims["paise"]

        def operation(records):
            row = self._assessment(records, actor, item_id, lock=True)
            existing = records.reference(reference)
            if existing is not None:
                return self._check_reference(existing, row, amount)
            if self.clock().timestamp() >= claims["exp"]:
                raise OperationProblem(410, "SIMULATION_EXPIRED", "This simulated intent expired. Generate a new QR code.")
            self._amount(row, records.paid(row), amount)
            payment = records.save(FeeLedger(entry_kind="payment", assessment_id=row.id, student_id=row.student_id,
                                              hostel_code=row.hostel_code, amount_paise=amount, simulation_ref=reference))
            return payment_view(payment), True

        try:
            return self.write(actor, operation)
        except IntegrityError as error:
            cause = error.orig
            if (getattr(getattr(cause, "diag", None), "constraint_name", None) != "uq_fee_ledger_simulation_ref"
                    and str(cause) != "UNIQUE constraint failed: fee_ledger.simulation_ref"):
                raise
            # A matching reference can appear under a different assessment lock.
            with self.sessions() as db:
                records = self.records_type(db)
                row = self._assessment(records, actor, item_id)
                existing = records.reference(reference)
                if existing is None:
                    raise
                return self._check_reference(existing, row, amount)
