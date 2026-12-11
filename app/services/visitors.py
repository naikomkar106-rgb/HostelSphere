"""Visitor entry, checkout and append-only missing-checkout correction."""

from datetime import timezone
from hmac import digest
from re import fullmatch, sub

from app.models import HostelActivity
from app.models.base import utc_now
from app.repositories.hostel_records import HostelRecords
from app.services.hostel_operations import HostelOperations, OperationProblem


def visit_view(row):
    visit, correction, usn, full_name, room_number = row
    return {
        "id": visit.id, "host_student_id": visit.student_id, "host_usn": usn,
        "host_full_name": full_name, "host_room": room_number,
        "visitor_name": visit.visitor_name, "visitor_contact": "******" + visit.visitor_contact[-4:],
        "purpose": visit.visit_purpose, "entry_at": visit.entry_at,
        "exit_at": correction.exit_at if correction is not None else visit.exit_at,
        "corrected_by": correction.corrected_by if correction is not None else None,
        "correction_reason": correction.correction_reason if correction is not None else None,
        "corrected_at": correction.corrected_at if correction is not None else None,
    }


class VisitorService(HostelOperations):
    def __init__(self, sessions, key):
        super().__init__(sessions, key, b"visitors/v1")

    def list(self, actor, state, search, limit, cursor):
        hostel = self.hostel(actor, "warden")
        search = search.strip()
        scope = [actor.id, hostel, state, digest(self.key, search.encode(), "sha256").hex(), limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            rows = HostelRecords(db).visit_rows(hostel, before=before, limit=limit + 1,
                                                state=state, search=search)
            return self.page_result([visit_view(row) for row in rows], limit, scope)

    def enter(self, actor, host_student_id, visitor_name, visitor_contact, purpose):
        hostel = self.hostel(actor, "warden")
        number = sub(r"[ -]", "", visitor_contact)
        if not fullmatch(r"(?:\+91)?[6-9][0-9]{9}", number):
            raise OperationProblem(422, "CONTACT_INVALID", "Enter a valid Indian mobile number.")

        def perform(records):
            if records.host(hostel, host_student_id) is None:
                raise OperationProblem(404, "STUDENT_NOT_FOUND", "No eligible student matches this host.")
            visit = records.save(HostelActivity(
                kind="visit", hostel_code=hostel, student_id=host_student_id, actor_id=actor.id,
                visitor_name=visitor_name, visitor_contact="+91" + number[-10:],
                visit_purpose=purpose, entry_at=utc_now(),
            ))
            return visit_view(records.visit_rows(hostel, item_id=visit.id, limit=1)[0])

        return self.write(actor, perform)

    def checkout(self, actor, item_id, exit_at, correction_reason):
        hostel = self.hostel(actor, "warden")
        if (exit_at is None) != (correction_reason is None):
            raise OperationProblem(422, "CHECKOUT_CORRECTION_INVALID", "A correction needs an exit time and a reason.")

        def perform(records):
            visit = records.visit(hostel, item_id, lock=True)
            if visit is None:
                raise OperationProblem(404, "VISIT_NOT_FOUND", "Visit not found.")
            if visit.exit_at is not None or records.correction(visit) is not None:
                raise OperationProblem(409, "VISIT_STATE_CONFLICT", "This visit has already been checked out.")
            now = utc_now()
            if exit_at is None:
                if now < visit.entry_at:
                    raise OperationProblem(409, "VISIT_STATE_CONFLICT", "Checkout would precede entry.")
                visit.exit_at = now
                records.session.flush()
            else:
                effective = exit_at.astimezone(timezone.utc)
                if effective < visit.entry_at or effective > now:
                    raise OperationProblem(422, "CHECKOUT_CORRECTION_INVALID", "Exit must be between entry and now.")
                records.save(HostelActivity(
                    kind="visit_checkout_correction", hostel_code=hostel, actor_id=actor.id,
                    corrected_by=actor.id, corrected_at=now, visit_id=visit.id, exit_at=effective,
                    correction_reason=correction_reason,
                ))
            return visit_view(records.visit_rows(hostel, item_id=visit.id, limit=1)[0])

        return self.write(actor, perform)
