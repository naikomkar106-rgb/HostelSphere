"""Complaint lifecycle and immutable reopening audit events."""

from app.models import Complaint
from app.models.base import utc_now
from app.repositories.hostel_records import HostelRecords
from app.services.hostel_operations import HostelOperations, OperationProblem

TRANSITIONS = {"submitted": "acknowledged", "acknowledged": "in_progress",
               "in_progress": "resolved", "reopened": "in_progress"}


def complaint_view(item, warden, student=None):
    fields = ("id", "title", "description", "category", "priority", "status", "ai_assisted",
              "created_at", "reopen_requested", "reopen_reason", "reopen_requested_at",
              "reopen_decision", "reopen_decided_by", "reopen_decided_at")
    if warden:
        fields += ("student_id", "suggested_solution", "solution_reviewed_at")
    return {field: getattr(item, field) for field in fields} | (student or {})


class ComplaintService(HostelOperations):
    def __init__(self, sessions, key):
        super().__init__(sessions, key, b"complaints/v1")

    @staticmethod
    def _get(records, actor, item_id, *, lock=False):
        item = records.complaint(actor, item_id, lock=lock)
        if item is None:
            raise OperationProblem(404, "COMPLAINT_NOT_FOUND", "Complaint not found.")
        return item

    def list(self, actor, status, category, priority, limit, cursor):
        hostel = self.hostel(actor, "student", "warden")
        scope = [actor.id, actor.role, hostel, status, category, priority, limit]
        before = self.page_start(cursor, scope)
        filters = ((Complaint.status, status), (Complaint.category, category), (Complaint.priority, priority))
        with self.sessions() as db:
            records = HostelRecords(db)
            rows = records.complaints(actor, filters, before, limit + 1)
            staff = actor.role == "warden"
            people = records.complaint_students(hostel, {row.student_id for row in rows}) if staff and rows else {}
            return self.page_result([complaint_view(row, staff, people.get(row.student_id)) for row in rows], limit, scope)

    def read(self, actor, item_id):
        self.hostel(actor, "student", "warden")
        with self.sessions() as db:
            records = HostelRecords(db)
            item = self._get(records, actor, item_id)
            staff = actor.role == "warden"
            student = records.complaint_students(actor.hostel_code, {item.student_id}).get(item.student_id) if staff else None
            return complaint_view(item, staff, student)

    def file(self, actor, title, description, category, priority):
        hostel = self.hostel(actor, "student")

        def perform(records):
            item = records.save(Complaint(student_id=actor.id, hostel_code=hostel, title=title,
                                          description=description, category=category, priority=priority,
                                          ai_assisted=False,
                                          status="submitted", reopen_requested=False))
            return complaint_view(item, False)

        return self.write(actor, perform)

    def status(self, actor, item_id, expected_status, status):
        self.hostel(actor, "warden")

        def perform(records):
            item = self._get(records, actor, item_id, lock=True)
            if item.status != expected_status:
                raise OperationProblem(409, "STATUS_CONFLICT", "Complaint status changed. Refresh and try again.")
            if status != TRANSITIONS.get(item.status):
                raise OperationProblem(409, "TRANSITION_NOT_ALLOWED", "That status transition is not allowed.")
            item.status = status
            if status == "resolved":
                item.resolved_by_id, item.resolved_at = actor.id, utc_now()
            return complaint_view(item, True)

        return self.write(actor, perform)
