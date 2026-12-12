"""Draft, explicit approval, publication and retained withdrawal history."""

from hashlib import sha256
from hmac import compare_digest
from json import dumps

from app.models import Notice
from app.models.base import utc_now
from app.repositories.notices import NoticeRecords
from app.services.ai_receipts import DraftReceipts
from app.services.hostel_operations import HostelOperations, OperationProblem


def review_digest(row):
    body = [row.id, row.hostel_code, row.title, row.body, row.language, row.ai_assisted, row.department_code]
    return sha256(dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def notice_view(row, role):
    data = {"id": row.id, "title": row.title, "body": row.body, "language": row.language,
            "published_at": row.published_at, "department_code": row.department_code}
    if role in ("principal", "hod"):
        data["hostel_code"] = row.hostel_code
    if role == "warden":
        data.update(created_at=row.created_at, approved_at=row.approved_at, withdrawn_at=row.withdrawn_at,
                    ai_assisted=row.ai_assisted, reviewed_digest=review_digest(row) if row.published_at is None else None)
    return data


class NoticeService(HostelOperations):
    records_type = NoticeRecords

    def __init__(self, sessions, key, *, clock=utc_now):
        super().__init__(sessions, key, b"notice-cursor/v1")
        self.clock = clock
        self.receipts = DraftReceipts(key, clock=clock)

    def _reader(self, actor):
        if actor.role in ("student", "warden"):
            self.hostel(actor, actor.role)
        elif actor.role != "principal" and (actor.role != "hod" or not actor.department_code):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")

    def list(self, actor, state, limit, cursor):
        self._reader(actor)
        if state is not None and actor.role != "warden":
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Only wardens can filter notice history by state.")
        scope = [actor.id, actor.role, actor.hostel_code, actor.department_code, state, limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            rows = self.records_type(db).notices(actor, state, before, limit + 1)
            return self.page_result([notice_view(row, actor.role) for row in rows], limit, scope)

    @staticmethod
    def _notice(records, actor, item_id, *, lock=False):
        row = records.notice(actor, item_id, lock=lock)
        if row is None:
            raise OperationProblem(404, "NOTICE_NOT_FOUND", "Notice not found.")
        return row

    def read(self, actor, item_id):
        self._reader(actor)
        with self.sessions() as db:
            return notice_view(self._notice(self.records_type(db), actor, item_id), actor.role)

    @staticmethod
    def _draft(row):
        if row.published_at is not None:
            raise OperationProblem(409, "NOTICE_NOT_DRAFT", "Only an unpublished draft can be edited or approved.")

    def create(self, actor, title, body, language, draft_token, department_code=None):
        hostel = self.hostel(actor, "warden")

        def operation(records):
            self._audience(records, department_code)
            assisted = draft_token is not None
            if assisted:
                self.receipts.verify(draft_token, actor, "notice", language=language)
            row = records.save(Notice(hostel_code=hostel, author_id=actor.id, title=title,
                                      body=body, language=language, ai_assisted=assisted, department_code=department_code))
            return notice_view(row, actor.role)

        return self.write(actor, operation)

    @staticmethod
    def _audience(records, code):
        if code is not None and code not in records.session.info["departments"]:
            raise OperationProblem(422, "INVALID_AUDIENCE", "Choose an available department.")

    def edit(self, actor, item_id, changes, draft_token):
        self.hostel(actor, "warden")

        def operation(records):
            row = self._notice(records, actor, item_id, lock=True)
            self._draft(row)
            if draft_token is not None:
                self.receipts.verify(draft_token, actor, "notice", language=changes.get("language", row.language))
                row.ai_assisted = True
            self._audience(records, changes.get("department_code", row.department_code))
            for field, value in changes.items():
                setattr(row, field, value)
            row.approved_by_id = row.approved_at = None
            return notice_view(row, actor.role)

        return self.write(actor, operation)

    def publish(self, actor, item_id, approved, reviewed_digest):
        self.hostel(actor, "warden")
        if approved is not True:
            raise OperationProblem(422, "APPROVAL_REQUIRED", "Confirm approval before publishing.")

        def operation(records):
            row = self._notice(records, actor, item_id, lock=True)
            self._draft(row)
            if not compare_digest(review_digest(row), reviewed_digest):
                raise OperationProblem(409, "NOTICE_CHANGED", "The draft changed. Review the current content.")
            row.approved_by_id = actor.id
            row.approved_at = row.published_at = self.clock()
            return notice_view(row, actor.role)

        return self.write(actor, operation)

    def withdraw(self, actor, item_id):
        self.hostel(actor, "warden")

        def operation(records):
            row = self._notice(records, actor, item_id, lock=True)
            if row.published_at is None:
                raise OperationProblem(404, "PUBLICATION_NOT_FOUND", "This notice was never published.")
            if row.withdrawn_at is None:
                row.withdrawn_at = max(self.clock(), row.published_at)

        self.write(actor, operation)
