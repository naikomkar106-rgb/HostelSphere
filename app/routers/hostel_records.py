"""Existing catalogue entries for complaints and visitors, plus protected HTML views."""

from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool, StringConstraints, field_validator, model_validator

from app.routers.auth import PAGE_HEADERS, PRIVATE, templates
from app.routers.auth_dependencies import AuthProblem, AuthSession, authenticate_request, require_roles, scoped_session
from app.routers.rooms import Cursor, PageSize, PositiveInt, ResourceId, require_json
from app.services.hostel_operations import OperationProblem

api = APIRouter(prefix="/api/v1", tags=["complaints and visitors"])
pages = APIRouter(include_in_schema=False)

Student = Annotated[AuthSession, Depends(require_roles("student"))]
Warden = Annotated[AuthSession, Depends(require_roles("warden"))]
ComplaintReader = Annotated[AuthSession, Depends(require_roles("student", "warden"))]
Category = Literal["electrical", "plumbing", "cleanliness", "internet", "furniture", "safety", "other"]
Priority = Literal["low", "medium", "high"]
Status = Literal["submitted", "acknowledged", "in_progress", "resolved", "reopened"]
Decision = Literal["approved", "rejected"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$")]
Details = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000, pattern=r"^[^\x00]+$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]
Contact = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00]+$")]
Purpose = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^\x00]+$")]
Proof = Annotated[str, StringConstraints(min_length=1, max_length=4096)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ComplaintDraft(Payload):
    title: Title
    description: Details
    category: Category
    priority: Priority
    draft_token: Proof | None = None
    approve_ai: StrictBool = False


class ComplaintStatus(Payload):
    expected_status: Status
    status: Status | None = None
    reopen_decision: Decision | None = None

    @model_validator(mode="after")
    def single_action(self):
        if (self.status is None) == (self.reopen_decision is None):
            raise ValueError("Choose one status action.")
        return self


class Reopening(Payload):
    reason: Details


class SolutionReview(Payload):
    draft_token: Proof
    suggested_solution: Details
    approve: StrictBool


class VisitEntry(Payload):
    host_student_id: PositiveInt
    visitor_name: Name
    visitor_contact: Contact
    purpose: Purpose


class VisitCheckout(Payload):
    exit_at: AwareDatetime | None = None
    correction_reason: Details | None = None

    @field_validator("exit_at", mode="before")
    @classmethod
    def require_timestamp_text(cls, value):
        if not isinstance(value, str):
            raise ValueError("Use an ISO timestamp with an offset.")
        return value

    @model_validator(mode="after")
    def require_correction_fields(self):
        if self.model_fields_set and (self.exit_at is None or self.correction_reason is None):
            raise ValueError("Provide both fields for a correction or omit both for ordinary checkout.")
        return self


def response(data, status=200, location=None):
    headers = PRIVATE.copy()
    if location:
        headers["Location"] = location
    return JSONResponse(jsonable_encoder(data), status_code=status, headers=headers)


@api.get("/complaints")
def list_complaints(request: Request, session: ComplaintReader, status: Status | None = None,
                    category: Category | None = None, priority: Priority | None = None,
                    limit: PageSize = 20, cursor: Cursor = None):
    return response(request.app.state.complaints.list(session.identity, status, category, priority, limit, cursor))


@api.get("/complaints/{complaint_id}")
def read_complaint(complaint_id: ResourceId, request: Request, session: ComplaintReader):
    return response({"data": request.app.state.complaints.read(session.identity, complaint_id)})


@api.post("/complaints", status_code=201, dependencies=[Depends(require_json)])
def file_complaint(payload: ComplaintDraft, request: Request, session: Student):
    item = request.app.state.complaints.file(session.identity, **payload.model_dump())
    return response({"data": item}, 201, f"/api/v1/complaints/{item['id']}")


@api.patch("/complaints/{complaint_id}/status", dependencies=[Depends(require_json)])
def change_status(complaint_id: ResourceId, payload: ComplaintStatus, request: Request, session: Warden):
    item = request.app.state.complaints.status(session.identity, complaint_id, **payload.model_dump())
    return response({"data": item})


@api.post("/complaints/{complaint_id}/reopen-requests", status_code=201, dependencies=[Depends(require_json)])
def request_reopening(complaint_id: ResourceId, payload: Reopening, request: Request, session: Student):
    return response({"data": request.app.state.complaints.request_reopen(
        session.identity, complaint_id, payload.reason,
    )}, 201)


@api.put("/complaints/{complaint_id}/solution-review", dependencies=[Depends(require_json)])
def review_solution(complaint_id: ResourceId, payload: SolutionReview, request: Request, session: Warden):
    item = request.app.state.complaints.review_solution(session.identity, complaint_id, **payload.model_dump())
    return response({"data": item})


@api.get("/visits")
def list_visits(request: Request, session: Warden, state: Literal["open", "closed"] | None = None,
                limit: PageSize = 20, cursor: Cursor = None,
                search: Annotated[str, Header(alias="X-Visit-Search", max_length=1440)] = ""):
    try:
        query = unquote(search, errors="strict")
        if len(query) > 120 or "\x00" in query:
            raise ValueError
    except ValueError:
        raise OperationProblem(422, "INVALID_INPUT", "Invalid visitor search text.") from None
    return response(request.app.state.visitors.list(session.identity, state, query, limit, cursor))


@api.post("/visits", status_code=201, dependencies=[Depends(require_json)])
def enter_visit(payload: VisitEntry, request: Request, session: Warden):
    return response({"data": request.app.state.visitors.enter(session.identity, **payload.model_dump())}, 201)


@api.put("/visits/{visit_id}/checkout")
def checkout_visit(visit_id: ResourceId, request: Request, session: Warden, payload: VisitCheckout | None = None):
    item = request.app.state.visitors.checkout(session.identity, visit_id, **(payload or VisitCheckout()).model_dump())
    return response({"data": item})


def render_page(request, template, roles, *, headers=PAGE_HEADERS, require_hostel=True, allow_admin_scope=True):
    session = authenticate_request(request)
    if session is None:
        return RedirectResponse("/login?next=/attendance" if template == "attendance.html" else "/login",
                                status_code=303, headers=PRIVATE)
    if not allow_admin_scope and session.identity.role not in roles:
        raise AuthProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    session = scoped_session(request, session, roles)
    if require_hostel and not session.identity.hostel_code:
        raise AuthProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    csrf = request.app.state.session_security.csrf_token(session.claims)
    return templates.TemplateResponse(
        request, template, context={"identity": session.identity, "csrf_token": csrf,
                                    "hostels": sorted(request.app.state.hostels),
                                    "departments": sorted(request.app.state.departments),
                                    "active_year": request.app.state.academic_year.read(session.identity).get(session.identity.hostel_code)
                                    if template == "fees.html" else None}, headers=headers,
    )


@pages.get("/complaints", response_class=HTMLResponse)
def complaints_page(request: Request):
    return render_page(request, "complaints.html", ("student", "warden"))


@pages.get("/warden/visitors", response_class=HTMLResponse)
def visitors_page(request: Request):
    return render_page(request, "visitors.html", ("warden",))
