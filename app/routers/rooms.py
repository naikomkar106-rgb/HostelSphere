"""Approved room API contracts. Persistence stays in the service and repository."""

from dataclasses import asdict
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.room_layout import FLOORS, ROOM_POSITIONS
from app.routers.auth import PAGE_HEADERS, PRIVATE, templates
from app.routers.auth_dependencies import AuthProblem, AuthSession, authenticate_request, require_roles, scoped_session
from app.services.rooms import RoomProblem

api = APIRouter(prefix="/api/v1", tags=["rooms"])
pages = APIRouter(include_in_schema=False)


@pages.get("/warden/rooms", response_class=HTMLResponse)
def warden_rooms(request: Request) -> Response:
    session = authenticate_request(request)
    if session is None:
        return RedirectResponse("/login", status_code=303, headers=PRIVATE)
    session = scoped_session(request, session, ("warden",))
    if not session.identity.hostel_code:
        raise AuthProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    usn = request.headers.get("x-student-usn")
    search = request.headers.get("x-student-search")
    if usn is not None or search is not None:
        try:
            if search is None:
                students = [request.app.state.rooms.find_student_for_allocation(session.identity, usn)]
            else:
                try:
                    if len(search) > 1440 or usn is not None:
                        raise ValueError
                    term = unquote(search, errors="strict")
                except ValueError:
                    raise RoomProblem(422, "INVALID_SEARCH", "Enter a valid student name or USN.") from None
                students = request.app.state.rooms.search_students_for_allocation(session.identity, term)
        except RoomProblem as problem:
            return templates.TemplateResponse(
                request, "room_student_result.html", context={"lookup_error": problem.message},
                status_code=problem.status, headers=PAGE_HEADERS,
            )
        return templates.TemplateResponse(
            request, "room_student_result.html", context={"students": students[:25], "more": len(students) > 25},
            headers=PAGE_HEADERS,
        )
    floors = [(prefix, name, [room for room in ROOM_POSITIONS if room.startswith(prefix)])
              for prefix, name in FLOORS]
    proof = request.app.state.session_security.csrf_token(session.claims)
    return templates.TemplateResponse(
        request, "rooms.html", context={"floors": floors, "position_count": len(ROOM_POSITIONS),
                                         "hostel": session.identity.hostel_code, "identity": session.identity, "admin_scope": session.identity.admin_scope,
                                         "csrf_token": proof},
        headers=PAGE_HEADERS,
    )

RoomType = Literal["attached", "non_attached"]
RoomNumber = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=32, pattern=r"^[^\x00-\x1f\x7f]+$",
)]
PositiveInt = Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]
SharingCapacity = Annotated[int, Field(strict=True, ge=1, le=3)]
ResourceId = Annotated[int, Path(ge=1, le=2**31 - 1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[str | None, Query(min_length=1, max_length=2048)]
Warden = Annotated[AuthSession, Depends(require_roles("warden"))]
Student = Annotated[AuthSession, Depends(require_roles("student"))]


def require_json(request: Request) -> None:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise AuthProblem(415, "UNSUPPORTED_MEDIA_TYPE", "Send room details as JSON.")


class CreateRoom(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_number: RoomNumber
    room_type: RoomType
    capacity: SharingCapacity


class NonemptyRoomUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def reject_empty_and_null(self):
        if not self.model_fields_set or any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Provide at least one field and omit fields that are unchanged.")
        return self


class EditRoom(NonemptyRoomUpdate):
    room_number: RoomNumber | None = None
    room_type: RoomType | None = None
    capacity: SharingCapacity | None = None


class ConfirmRoom(NonemptyRoomUpdate):
    room_id: PositiveInt | None = None
    preferred_room_type: RoomType | None = None
    confirmed_room_type: RoomType | None = None


def private_json(payload: dict, status_code: int = 200) -> JSONResponse:
    return JSONResponse(payload, status_code=status_code, headers={"Cache-Control": "no-store"})


@api.get("/me/room")
def own_room(request: Request, session: Student) -> JSONResponse:
    room = request.app.state.rooms.own_room(session.identity)
    return private_json({"data": {"room": asdict(room) if room is not None else None}})


@api.get("/rooms")
def list_rooms(request: Request, session: Warden, room_type: RoomType | None = None,
               available_only: bool = False, limit: PageSize = 20, cursor: Cursor = None) -> JSONResponse:
    return private_json(request.app.state.rooms.list_rooms(
        session.identity, room_type=room_type, available_only=available_only, limit=limit, cursor=cursor,
    ))


@api.post("/rooms", status_code=201, dependencies=[Depends(require_json)])
def create_room(payload: CreateRoom, request: Request, session: Warden) -> JSONResponse:
    room = request.app.state.rooms.create(session.identity, payload.model_dump())
    return private_json({"data": asdict(room)}, status_code=201)


@api.patch("/rooms/{room_id}", dependencies=[Depends(require_json)])
def edit_room(room_id: ResourceId, payload: EditRoom, request: Request, session: Warden) -> JSONResponse:
    room = request.app.state.rooms.edit(session.identity, room_id, payload.model_dump(exclude_unset=True))
    return private_json({"data": asdict(room)})


@api.get("/students/{student_id}/room-suggestions")
def suggest_rooms(student_id: ResourceId, request: Request, session: Warden,
                  preferred_room_type: RoomType | None = None, limit: PageSize = 20,
                  cursor: Cursor = None) -> JSONResponse:
    return private_json(request.app.state.rooms.suggest(
        session.identity, student_id, preferred_room_type=preferred_room_type, limit=limit, cursor=cursor,
    ))


@api.put("/students/{student_id}/room", dependencies=[Depends(require_json)])
def confirm_room(student_id: ResourceId, payload: ConfirmRoom, request: Request, session: Warden) -> JSONResponse:
    result = request.app.state.rooms.confirm(
        session.identity, student_id, **payload.model_dump(exclude_unset=True),
    )
    return private_json({"data": result})
