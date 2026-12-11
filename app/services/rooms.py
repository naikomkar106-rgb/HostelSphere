"""Room business rules, pagination and write transaction ownership."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from hmac import digest
from re import fullmatch
from sqlite3 import SQLITE_BUSY, SQLITE_LOCKED
from time import sleep
from typing import TypeVar

import jwt
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.room_layout import ROOM_ORDER, SHARING_CAPACITIES
from app.models import Room
from app.models.base import utc_now
from app.repositories.rooms import RoomPosition, RoomRepository, StudentSelection
from app.services.authentication import Identity

T = TypeVar("T")


class RoomProblem(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True)
class RoomView:
    id: int
    room_number: str
    room_type: str
    capacity: int
    occupied: int
    available_beds: int

    @classmethod
    def from_room(cls, room: Room, occupied: int) -> "RoomView":
        return cls(room.id, room.room_number, room.room_type, room.capacity,
                   occupied, room.capacity - occupied)


class RoomService:
    def __init__(self, sessions: sessionmaker[Session], signing_key: bytes) -> None:
        self._sessions = sessions
        self._cursor_key = digest(signing_key, b"hostelsphere/room-cursor/v3", "sha256")

    @staticmethod
    def _hostel(actor: Identity, role: str) -> str:
        if actor.role != role or not actor.hostel_code:
            raise RoomProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        return actor.hostel_code

    @staticmethod
    def _student(repository: RoomRepository, student_id: int, hostel: str, *, lock: bool = False):
        student = repository.student(student_id, hostel, lock=lock)
        if student is None:
            raise RoomProblem(404, "STUDENT_NOT_FOUND", "Student not found.")
        return student

    @staticmethod
    def _room_not_found() -> RoomProblem:
        return RoomProblem(404, "ROOM_NOT_FOUND", "Room not found.")

    @staticmethod
    def _validate_capacity(fields: dict) -> None:
        if "capacity" in fields:
            capacity = fields["capacity"]
            if type(capacity) is not int or capacity not in SHARING_CAPACITIES:
                raise RoomProblem(422, "INVALID_ROOM_CAPACITY", "Select a capacity of 1, 2, or 3.")

    def _position(self, cursor: str | None, context: list) -> RoomPosition | None:
        if cursor is None:
            return None
        try:
            claims = jwt.decode(cursor, self._cursor_key, algorithms=["HS256"])
            rank, beds, number, key = claims["position"]
            if (claims["context"] != context or type(rank) is not int or type(beds) is not int
                    or not isinstance(number, str) or type(key) is not int):
                raise ValueError
            return rank, beds, number, key
        except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
            raise RoomProblem(422, "INVALID_CURSOR", "Invalid room cursor for this listing.") from None

    def _page(self, repository: RoomRepository, hostel: str, context: list, limit: int,
              cursor: str | None, **filters) -> dict:
        rows = repository.page(hostel, limit=limit + 1, after=self._position(cursor, context), **filters)
        next_cursor = None
        if len(rows) > limit:
            rows = rows[:limit]
            next_cursor = jwt.encode(
                {"context": context, "position": rows[-1].order_key}, self._cursor_key, algorithm="HS256"
            )
        return {
            "data": [asdict(RoomView.from_room(row.room, row.occupied)) for row in rows],
            "page": {"next_cursor": next_cursor},
        }

    def own_room(self, actor: Identity) -> RoomView | None:
        hostel = self._hostel(actor, "student")
        with self._sessions() as session:
            repository = RoomRepository(session)
            student = self._student(repository, actor.id, hostel)
            if student.room_id is None:
                return None
            rows = repository.page(hostel, limit=1, room_id=student.room_id, include_legacy=True)
            if not rows:
                raise self._room_not_found()
            return RoomView.from_room(rows[0].room, rows[0].occupied)

    def find_student_for_allocation(self, actor: Identity, usn: str) -> StudentSelection:
        hostel = self._hostel(actor, "warden")
        usn = usn.strip()
        if not fullmatch(r"[A-Za-z0-9-]{1,32}", usn) or not usn.strip("-"):
            raise RoomProblem(422, "INVALID_USN", "Enter a USN of up to 32 letters, numbers or hyphens.")
        with self._sessions() as session:
            student = RoomRepository(session).student_by_usn(usn, hostel)
        if student is None:
            raise RoomProblem(404, "STUDENT_NOT_FOUND", "No eligible student matches this USN.")
        return student

    def search_students_for_allocation(self, actor: Identity, term: str) -> list[StudentSelection]:
        hostel = self._hostel(actor, "warden")
        term = term.strip()
        if not term or len(term) > 120 or any(ord(char) < 32 or ord(char) == 127 for char in term):
            raise RoomProblem(422, "INVALID_SEARCH", "Enter a student name or USN of up to 120 characters.")
        with self._sessions() as session:
            return RoomRepository(session).search_students(hostel, term.casefold(), 26)

    def list_rooms(self, actor: Identity, *, limit: int, cursor: str | None,
                   room_type: str | None, available_only: bool) -> dict:
        hostel = self._hostel(actor, "warden")
        context = ["rooms", actor.id, hostel, room_type, available_only, limit]
        with self._sessions() as session:
            return self._page(RoomRepository(session), hostel, context, limit, cursor,
                              room_type=room_type, available_only=available_only)

    def suggest(self, actor: Identity, student_id: int, *, limit: int, cursor: str | None,
                preferred_room_type: str | None) -> dict:
        hostel = self._hostel(actor, "warden")
        with self._sessions() as session:
            repository = RoomRepository(session)
            student = self._student(repository, student_id, hostel)
            preference = preferred_room_type or student.preferred_room_type
            confirmed = student.confirmed_room_type
            context = ["suggest", actor.id, hostel, student_id, confirmed, preference, limit]
            return self._page(repository, hostel, context, limit, cursor, room_type=confirmed,
                              available_only=True, ranked=True, preference=preference)

    def create(self, actor: Identity, fields: dict) -> RoomView:
        hostel = self._hostel(actor, "warden")
        if fields.get("room_number") not in ROOM_ORDER:
            raise RoomProblem(422, "INVALID_ROOM_IDENTIFIER", "Use a fixed room position from G1 to T18.")
        self._validate_capacity(fields)

        def operation(repository: RoomRepository) -> RoomView:
            room = Room(hostel_code=hostel, **fields)
            repository.add(room)
            return RoomView.from_room(room, 0)

        return self._write(actor.id, hostel, operation)

    def edit(self, actor: Identity, room_id: int, fields: dict) -> RoomView:
        hostel = self._hostel(actor, "warden")
        self._validate_capacity(fields)

        def operation(repository: RoomRepository) -> RoomView:
            room = repository.locked_rooms(hostel, {room_id}).get(room_id)
            if room is None or room.room_number not in ROOM_ORDER:
                raise self._room_not_found()
            if fields.get("room_number", room.room_number) != room.room_number:
                raise RoomProblem(409, "ROOM_IDENTIFIER_FIXED", "A room identifier cannot be changed.")
            occupied = repository.occupied(room.id)
            if fields.get("capacity", room.capacity) < occupied:
                raise RoomProblem(409, "CAPACITY_BELOW_OCCUPANCY", "Capacity is below current occupancy.")
            if occupied and fields.get("room_type", room.room_type) != room.room_type:
                raise RoomProblem(409, "ROOM_TYPE_MISMATCH", "An occupied room cannot change type.")
            for field, value in fields.items():
                setattr(room, field, value)
            return RoomView.from_room(room, occupied)

        return self._write(actor.id, hostel, operation)

    def confirm(self, actor: Identity, student_id: int, *, room_id: int | None = None,
                preferred_room_type: str | None = None, confirmed_room_type: str | None = None) -> dict:
        hostel = self._hostel(actor, "warden")

        def operation(repository: RoomRepository) -> dict:
            student = self._student(repository, student_id, hostel, lock=True)
            current_id = student.room_id
            destination_id = room_id if room_id is not None else current_id
            rooms = repository.locked_rooms(hostel, {key for key in (current_id, destination_id) if key is not None})
            if any(key is not None and key not in rooms for key in (current_id, destination_id)):
                raise self._room_not_found()
            room = rooms.get(destination_id)
            effective_type = confirmed_room_type or student.confirmed_room_type
            occupied = 0
            new_allocation = destination_id != current_id
            if room is not None:
                if new_allocation and (room.room_number not in ROOM_ORDER or room.capacity not in SHARING_CAPACITIES):
                    raise self._room_not_found()
                if effective_type is None:
                    raise RoomProblem(409, "ROOM_TYPE_UNCONFIRMED", "Confirm the student's room type first.")
                if room.room_type != effective_type:
                    raise RoomProblem(409, "ROOM_TYPE_MISMATCH", "The room must match the confirmed room type.")
                occupied = repository.occupied(room.id)
                if new_allocation and occupied >= room.capacity:
                    raise RoomProblem(409, "ROOM_FULL", "The room has no available beds.")
            if preferred_room_type is not None:
                student.preferred_room_type = preferred_room_type
            if confirmed_room_type is not None and confirmed_room_type != student.confirmed_room_type:
                student.confirmed_room_type = confirmed_room_type
                student.room_type_confirmed_by = actor.id
                student.room_type_confirmed_at = utc_now()
            if new_allocation:
                student.room_id = destination_id
            return {
                "room": asdict(RoomView.from_room(room, occupied + int(new_allocation))) if room else None,
                "preferred_room_type": student.preferred_room_type,
                "confirmed_room_type": student.confirmed_room_type,
            }

        return self._write(actor.id, hostel, operation)

    def _write(self, actor_id: int, hostel: str, operation: Callable[[RoomRepository], T]) -> T:
        for attempt in range(3):
            try:
                with self._sessions.begin() as session:
                    if session.get_bind().dialect.name == "sqlite":
                        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
                    repository = RoomRepository(session)
                    if not repository.warden_in_hostel(actor_id, hostel):
                        raise RoomProblem(403, "ROLE_FORBIDDEN", "Access denied.")
                    result = operation(repository)
                return result
            except IntegrityError as error:
                original = error.orig
                if (getattr(getattr(original, "diag", None), "constraint_name", None)
                        == "uq_rooms_hostel_code_room_number"
                        or str(original) == "UNIQUE constraint failed: rooms.hostel_code, rooms.room_number"):
                    raise RoomProblem(409, "ROOM_NUMBER_EXISTS", "That room number already exists in this hostel.") from None
                raise
            except DBAPIError as error:
                original = error.orig
                sqlite_code = getattr(original, "sqlite_errorcode", 0) or 0
                transient = ((sqlite_code & 255) in (SQLITE_BUSY, SQLITE_LOCKED)
                             or getattr(original, "sqlstate", None) in {"40001", "40P01", "55P03"})
                if not transient and not error.connection_invalidated:
                    raise
                if attempt == 2 or error.connection_invalidated:
                    raise RoomProblem(503, "ROOM_WRITE_UNAVAILABLE", "Room changes are temporarily unavailable.") from None
                sleep(0.025 * (attempt + 1))
        raise AssertionError("Room write retry loop did not return.")
