"""Approved fee endpoints and the protected student and warden page."""

from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import Field, SecretStr, StrictBool

from app.routers.auth import PAGE_HEADERS
from app.routers.auth_dependencies import AuthSession, require_roles
from app.routers.hostel_records import Payload, Student, Warden, render_page, response
from app.routers.rooms import Cursor, PageSize, PositiveInt, ResourceId, require_json
from app.services.hostel_operations import OperationProblem

api = APIRouter(prefix="/api/v1/fee-assessments", tags=["fees"])
pages = APIRouter(include_in_schema=False)
Reader = Annotated[AuthSession, Depends(require_roles("student", "warden"))]
Year = Annotated[int, Field(strict=True, ge=1, le=9999)]
FeeState = Literal["unassessed", "unpaid", "partial", "paid"]


class CreateAssessment(Payload):
    student_id: PositiveInt
    academic_year_start: Year


class CreateIntent(Payload):
    amount_paise: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class ConfirmPayment(Payload):
    simulation_token: SecretStr = Field(min_length=1, max_length=2048)
    confirm: StrictBool


@api.get("")
def list_assessments(
    request: Request, session: Reader,
    academic_year_start: Annotated[int | None, Query(ge=1, le=9999)] = None,
    student_id: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None,
    roster: bool = False, status: FeeState | None = None, limit: PageSize = 20, cursor: Cursor = None,
    search: Annotated[str, Header(alias="X-Fee-Student-Search", max_length=1440)] = "",
):
    try:
        term = unquote(search, errors="strict").strip()
        if len(term) > 120 or any(ord(char) < 32 for char in term):
            raise ValueError
    except ValueError:
        raise OperationProblem(422, "INVALID_INPUT", "Invalid student search text.") from None
    return response(request.app.state.fees.list(session.identity, academic_year_start, student_id,
                                                 roster, term, status, limit, cursor))


@api.post("", status_code=201, dependencies=[Depends(require_json)])
def post_assessment(payload: CreateAssessment, request: Request, session: Warden):
    item = request.app.state.fees.assess(session.identity, payload.student_id, payload.academic_year_start)
    return response({"data": item}, 201)


@api.get("/{assessment_id}/payments")
def payment_history(assessment_id: ResourceId, request: Request, session: Reader,
                    limit: PageSize = 20, cursor: Cursor = None):
    return response(request.app.state.fees.history(session.identity, assessment_id, limit, cursor))


@api.post("/{assessment_id}/payment-intents", status_code=201, dependencies=[Depends(require_json)])
def create_intent(assessment_id: ResourceId, payload: CreateIntent, request: Request, session: Student):
    return response({"data": request.app.state.fees.intent(session.identity, assessment_id, payload.amount_paise)}, 201)


@api.post("/{assessment_id}/payments", status_code=201, dependencies=[Depends(require_json)])
def confirm_payment(assessment_id: ResourceId, payload: ConfirmPayment, request: Request, session: Student):
    item, created = request.app.state.fees.confirm(
        session.identity, assessment_id, payload.simulation_token.get_secret_value(), payload.confirm,
    )
    return response({"data": item}, 201 if created else 200)


@pages.get("/fees")
def fee_page(request: Request):
    headers = {**PAGE_HEADERS, "Content-Security-Policy":
               PAGE_HEADERS["Content-Security-Policy"] + "; img-src 'self' data:"}
    return render_page(request, "fees.html", ("student", "warden"), headers=headers)
