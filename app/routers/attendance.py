"""Attendance catalogue routes and role-specific HTML views."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import AwareDatetime, Field, SecretStr, model_validator

from app.routers.auth import PAGE_HEADERS
from app.routers.hostel_records import Details, Payload, Student, Warden, render_page, response
from app.routers.auth_dependencies import CurrentUser, scoped_session
from app.routers.rooms import Cursor, PageSize, PositiveInt, ResourceId, require_json

api = APIRouter(prefix="/api/v1/attendance", tags=["attendance"])
pages = APIRouter(include_in_schema=False)
Latitude = Annotated[float, Field(ge=-90, le=90, strict=True, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, strict=True, allow_inf_nan=False)]


class SessionCommand(Payload):
    action: Literal["start", "close"] = "start"
    session_id: PositiveInt | None = None
    duration_minutes: Annotated[int, Field(ge=1, le=1440, strict=True)] = 15
    geofence_radius_m: Annotated[int, Field(ge=1, le=10000, strict=True)] = 100
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    opened_at: AwareDatetime | None = None
    closes_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def require_matching_fields(self):
        if self.action == "close":
            if self.session_id is None or self.model_fields_set - {"action", "session_id"}:
                raise ValueError("Close requires only a session ID.")
        elif self.session_id is not None or (self.latitude is None) != (self.longitude is None):
            raise ValueError("Start requires both coordinates or neither.")
        if (self.opened_at is None) != (self.closes_at is None):
            raise ValueError('Provide both opening and closing times.')
        return self


class QRCheckin(Payload):
    qr_token: SecretStr = Field(min_length=1, max_length=2048)
    latitude: Latitude
    longitude: Longitude


class PasswordCheckin(Payload):
    student_id: PositiveInt
    attendance_password: SecretStr = Field(min_length=1, max_length=72)


class Correction(Payload):
    effect: Literal["void", "reinstate"]
    reason: Details


@api.get("/sessions")
def list_sessions(request: Request, session: CurrentUser, state: Literal["open", "closed"] | None = None,
                  limit: PageSize = 20, cursor: Cursor = None):
    return response(request.app.state.attendance.sessions_list(scoped_session(request, session, ('student', 'warden', 'principal', 'hod')).identity, state, limit, cursor))


@api.post("/sessions", status_code=201, dependencies=[Depends(require_json)])
def change_session(payload: SessionCommand, request: Request, session: Warden):
    service = request.app.state.attendance
    if payload.action == "close":
        return response({"data": service.close(session.identity, payload.session_id)})
    return response({"data": service.start(session.identity, payload.duration_minutes,
                                          payload.geofence_radius_m, payload.latitude, payload.longitude,
                                          payload.opened_at, payload.closes_at)}, 201)


@api.post("/sessions/{session_id}/qr-token")
def issue_credential(session_id: ResourceId, request: Request, session: Warden,
                     credential: Literal["qr", "password"] = "qr"):
    origin = request.app.state.public_origin or str(request.base_url).rstrip("/")
    return response({"data": request.app.state.attendance.issue(
        session.identity, session_id, credential, origin + "/attendance#qr=",
    )})


@api.post("/sessions/{session_id}/check-ins/qr", status_code=201, dependencies=[Depends(require_json)])
def check_qr(session_id: ResourceId, payload: QRCheckin, request: Request, session: Student):
    return response({"data": request.app.state.attendance.check_qr(
        session.identity, session_id, payload.qr_token.get_secret_value(), payload.latitude, payload.longitude,
    )}, 201)


@api.post("/sessions/{session_id}/check-ins/password", status_code=201, dependencies=[Depends(require_json)])
def check_password(session_id: ResourceId, payload: PasswordCheckin, request: Request, session: Warden):
    return response({"data": request.app.state.attendance.check_password(
        session.identity, session_id, payload.student_id, payload.attendance_password.get_secret_value(),
    )}, 201)


@api.get("/daily")
def daily_attendance(request: Request, session: CurrentUser, day: date | None = None):
    actor = session.identity
    if actor.role == "admin":
        actor = scoped_session(request, session, ("warden",)).identity
    return response({"data": request.app.state.attendance.daily(actor, day)})


@api.get("/records")
def read_attendance(request: Request, session: CurrentUser,
                    session_id: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None,
                    roster: bool = False, limit: PageSize = 20, cursor: Cursor = None):
    return response(request.app.state.attendance.history(scoped_session(request, session, ('student', 'warden', 'principal', 'hod')).identity, session_id, roster, limit, cursor))


@api.post("/records/{attendance_id}/corrections", status_code=201, dependencies=[Depends(require_json)])
def correct_attendance(attendance_id: ResourceId, payload: Correction, request: Request, session: Warden):
    return response({"data": request.app.state.attendance.correct(
        session.identity, attendance_id, payload.effect, payload.reason,
    )}, 201)


@pages.get("/attendance", response_class=HTMLResponse)
def attendance_page(request: Request):
    headers = {**PAGE_HEADERS, "Content-Security-Policy": PAGE_HEADERS["Content-Security-Policy"]
               + "; img-src 'self' data:"}
    return render_page(request, "attendance.html", ("student", "warden", "principal", "hod"),
                       headers=headers, require_hostel=False)
