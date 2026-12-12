"""Existing notice catalogue routes and protected HTML view."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import StrictBool, StringConstraints, model_validator

from app.routers.auth import PRIVATE
from app.routers.auth_dependencies import CurrentUser, scoped_session
from app.routers.hostel_records import Payload, Proof, Title, Warden, render_page, response
from app.routers.rooms import Cursor, PageSize, ResourceId, require_json

api = APIRouter(prefix="/api/v1/notices", tags=["notices"])
pages = APIRouter(include_in_schema=False)
Language = Literal["en", "hi", "mr", "kn"]
State = Literal["draft", "published", "withdrawn"]
Department = Annotated[str, StringConstraints(min_length=1, max_length=32)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000, pattern=r"^[^\x00]+$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class NoticeDraft(Payload):
    title: Title
    body: Body
    language: Language
    department_code: Department | None = None
    draft_token: Proof | None = None


class NoticeEdit(Payload):
    title: Title | None = None
    body: Body | None = None
    language: Language | None = None
    department_code: Department | None = None
    draft_token: Proof | None = None

    @model_validator(mode="after")
    def require_content_change(self):
        fields = self.model_fields_set - {"draft_token"}
        if not fields or any(getattr(self, field) is None for field in fields - {"department_code"}):
            raise ValueError("Supply at least one non-null notice field.")
        return self


class Approval(Payload):
    approve: StrictBool
    reviewed_digest: Digest


@api.get("")
def list_notices(request: Request, session: CurrentUser, state: State | None = None,
                 limit: PageSize = 20, cursor: Cursor = None):
    return response(request.app.state.notices.list(scoped_session(request, session, ('student', 'warden', 'principal', 'hod')).identity, state, limit, cursor))


@api.get("/{notice_id}")
def read_notice(notice_id: ResourceId, request: Request, session: CurrentUser):
    return response({"data": request.app.state.notices.read(scoped_session(request, session, ('student', 'warden', 'principal', 'hod')).identity, notice_id)})


@api.post("", status_code=201, dependencies=[Depends(require_json)])
def save_notice(payload: NoticeDraft, request: Request, session: Warden):
    item = request.app.state.notices.create(session.identity, **payload.model_dump())
    return response({"data": item}, 201, f"/api/v1/notices/{item['id']}")


@api.patch("/{notice_id}", dependencies=[Depends(require_json)])
def edit_notice(notice_id: ResourceId, payload: NoticeEdit, request: Request, session: Warden):
    changes = payload.model_dump(exclude_unset=True, exclude={"draft_token"})
    item = request.app.state.notices.edit(session.identity, notice_id, changes, payload.draft_token)
    return response({"data": item})


@api.post("/{notice_id}/publication", status_code=201, dependencies=[Depends(require_json)])
def publish_notice(notice_id: ResourceId, payload: Approval, request: Request, session: Warden):
    item = request.app.state.notices.publish(session.identity, notice_id, payload.approve, payload.reviewed_digest)
    return response({"data": item}, 201)


@api.delete("/{notice_id}/publication", status_code=204)
def withdraw_notice(notice_id: ResourceId, request: Request, session: Warden):
    request.app.state.notices.withdraw(session.identity, notice_id)
    return Response(status_code=204, headers=PRIVATE)


@pages.get("/notices")
def notice_page(request: Request):
    return render_page(request, "notices.html", ("student", "warden", "principal", "hod"), require_hostel=False)
