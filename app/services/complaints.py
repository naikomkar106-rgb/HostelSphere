"""Complaint lifecycle and immutable reopening audit events."""

from app.models import Complaint, HostelActivity
from app.models.base import utc_now
from app.repositories.hostel_records import HostelRecords
from app.services.ai_privacy import ISSUES, safe_concepts
from app.services.ai_receipts import DraftReceipts
from app.services.hostel_operations import HostelOperations, OperationProblem

TRANSITIONS = {"submitted": "acknowledged", "acknowledged": "in_progress",
               "in_progress": "resolved", "reopened": "in_progress"}


def complaint_view(item, warden):
    fields = ("id", "title", "description", "category", "priority", "status", "ai_assisted",
              "created_at", "reopen_requested", "reopen_reason", "reopen_requested_at",
              "reopen_decision", "reopen_decided_by", "reopen_decided_at")
    if warden:
        fields += ("student_id", "suggested_solution", "solution_reviewed_at")
    return {field: getattr(item, field) for field in fields}


class ComplaintService(HostelOperations):
    def __init__(self, sessions, key):
        super().__init__(sessions, key, b"complaints/v1")
        self.receipts = DraftReceipts(key)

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
            rows = HostelRecords(db).complaints(actor, filters, before, limit + 1)
            return self.page_result([complaint_view(row, actor.role == "warden") for row in rows], limit, scope)

    def read(self, actor, item_id):
        self.hostel(actor, "student", "warden")
        with self.sessions() as db:
            return complaint_view(self._get(HostelRecords(db), actor, item_id), actor.role == "warden")

    def file(self, actor, title, description, category, priority, draft_token, approve_ai):
        hostel = self.hostel(actor, "student")
        assisted = draft_token is not None
        if assisted and approve_ai is not True:
            raise OperationProblem(422, "APPROVAL_REQUIRED", "Approve the final draft first.")
        if approve_ai and not assisted:
            raise OperationProblem(422, "DRAFT_INVALID", "AI draft proof is required.")

        def perform(records):
            if assisted:
                self.receipts.verify(draft_token, actor, "complaint")
            item = records.save(Complaint(student_id=actor.id, hostel_code=hostel, title=title,
                                          description=description, category=category, priority=priority,
                                          ai_assisted=assisted, student_approved_at=utc_now() if assisted else None,
                                          status="submitted", reopen_requested=False))
            return complaint_view(item, False)

        return self.write(actor, perform)

    @staticmethod
    def _audit(records, actor, item, action):
        records.save(HostelActivity(
            hostel_code=item.hostel_code, kind="complaint_reopen", actor_id=actor.id,
            complaint_id=item.id, reopen_action=action, reopen_event_reason=item.reopen_reason,
        ))

    def request_reopen(self, actor, item_id, reason):
        self.hostel(actor, "student")

        def perform(records):
            item = self._get(records, actor, item_id, lock=True)
            if item.status != "resolved":
                raise OperationProblem(409, "COMPLAINT_NOT_RESOLVED", "Only resolved complaints can be reopened.")
            if item.reopen_requested:
                raise OperationProblem(409, "REOPEN_REQUEST_EXISTS", "A reopening request is already pending.")
            item.reopen_requested = True
            item.reopen_reason, item.reopen_requested_at = reason, utc_now()
            item.reopen_decision = item.reopen_decided_by = item.reopen_decided_at = None
            self._audit(records, actor, item, "requested")
            return {"complaint_id": item.id, "state": "pending"}

        return self.write(actor, perform)

    def status(self, actor, item_id, expected_status, status, reopen_decision):
        self.hostel(actor, "warden")

        def perform(records):
            item = self._get(records, actor, item_id, lock=True)
            if item.status != expected_status:
                raise OperationProblem(409, "STATUS_CONFLICT", "Complaint status changed. Refresh and try again.")
            if reopen_decision is not None:
                if item.status != "resolved" or not item.reopen_requested:
                    raise OperationProblem(409, "REOPEN_REQUEST_NOT_PENDING", "No reopening request is pending.")
                item.reopen_requested = False
                item.reopen_decision = reopen_decision
                item.reopen_decided_by, item.reopen_decided_at = actor.id, utc_now()
                if reopen_decision == "approved":
                    item.status = "reopened"
                    item.resolved_by_id = item.resolved_at = None
                self._audit(records, actor, item, reopen_decision)
            else:
                if status != TRANSITIONS.get(item.status) or status is None:
                    raise OperationProblem(409, "TRANSITION_NOT_ALLOWED", "That status transition is not allowed.")
                item.status = status
                if status == "resolved":
                    item.resolved_by_id, item.resolved_at = actor.id, utc_now()
            return complaint_view(item, True)

        return self.write(actor, perform)

    def solution_source(self, actor, item_id):
        self.hostel(actor, "warden")
        with self.sessions() as db:
            item = self._get(HostelRecords(db), actor, item_id)
            concepts = safe_concepts(item.title + "\n" + item.description, ISSUES, optional=True)
            return concepts, item.category, self.receipts.complaint_snapshot(item)

    def review_solution(self, actor, item_id, draft_token, suggested_solution, approve):
        self.hostel(actor, "warden")

        def perform(records):
            item = self._get(records, actor, item_id, lock=True)
            if approve is not True:
                raise OperationProblem(422, "APPROVAL_REQUIRED", "Review the suggestion before saving it.")
            claims = self.receipts.verify(draft_token, actor, "solution", complaint=item_id)
            if claims.get("snapshot") != self.receipts.complaint_snapshot(item):
                raise OperationProblem(409, "DRAFT_STALE", "The complaint changed. Generate a new suggestion.")
            suggestion = claims.get("suggestion")
            if suggestion != self.receipts.fingerprint(suggested_solution):
                raise OperationProblem(422, "DRAFT_INVALID", "The reviewed suggestion does not match the generated text.")
            if item.suggested_solution != suggested_solution or item.solution_reviewed_by_id != actor.id:
                item.suggested_solution = suggested_solution
                item.solution_reviewed_by_id = actor.id
                item.solution_reviewed_at = utc_now()
            return complaint_view(item, True)

        return self.write(actor, perform)
