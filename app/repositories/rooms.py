"""Scoped room persistence. A service owns each transaction."""

from dataclasses import dataclass
from heapq import nsmallest
from operator import itemgetter

from sqlalchemy import and_, case, func, literal, select
from sqlalchemy.orm import Session, load_only

from app.core.room_layout import ROOM_ORDER, ROOM_POSITIONS, SHARING_CAPACITIES
from app.models import Room, UserAccount

RoomPosition = tuple[int, int, str, int]


def room_order(position: RoomPosition) -> tuple[int, int, int, int]:
    preference_rank, inverse_beds, number, room_id = position
    return preference_rank, inverse_beds, ROOM_ORDER.get(number, len(ROOM_POSITIONS)), room_id


@dataclass(frozen=True)
class RoomCount:
    room: Room
    occupied: int
    order_key: RoomPosition


@dataclass(frozen=True)
class StudentSelection:
    id: int
    usn: str
    allocated: bool
    room_number: str | None
    full_name: str | None


class RoomRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.dialect = session.get_bind().dialect.name

    def student(self, student_id: int, hostel: str, *, lock: bool = False) -> UserAccount | None:
        query = select(UserAccount).where(
            UserAccount.id == student_id, UserAccount.role == "student", UserAccount.hostel_code == hostel,
            UserAccount.is_active.is_(True),
        ).options(load_only(
            UserAccount.id, UserAccount.room_id, UserAccount.preferred_room_type,
            UserAccount.confirmed_room_type, UserAccount.room_type_confirmed_by,
            UserAccount.room_type_confirmed_at, UserAccount.hostel_code,
            UserAccount.department_code, raiseload=True,
        ))
        if lock and self.dialect == "postgresql":
            query = query.with_for_update()
        return self.session.scalar(query)

    def student_by_usn(self, usn: str, hostel: str) -> StudentSelection | None:
        query = (
            select(UserAccount.id, UserAccount.usn, UserAccount.room_id, Room.room_number, UserAccount.full_name)
            .outerjoin(Room, and_(Room.id == UserAccount.room_id, Room.hostel_code == hostel))
            .where(UserAccount.usn == usn, UserAccount.role == "student",
                   UserAccount.is_active.is_(True), UserAccount.hostel_code == hostel)
        )
        row = self.session.execute(query).one_or_none()
        if row is None:
            return None
        return StudentSelection(row.id, row.usn, row.room_id is not None, row.room_number, row.full_name)

    def search_students(self, hostel: str, term: str, limit: int) -> list[StudentSelection]:
        query = (select(UserAccount.id, UserAccount.usn, UserAccount.room_id, Room.room_number, UserAccount.full_name)
                 .outerjoin(Room, and_(Room.id == UserAccount.room_id, Room.hostel_code == hostel))
                 .where(UserAccount.role == "student", UserAccount.is_active.is_(True),
                        UserAccount.hostel_code == hostel).order_by(UserAccount.usn, UserAccount.id))
        # Case folding in Python behaves consistently for Unicode on both supported engines.
        matches = []
        for row in self.session.execute(query.execution_options(yield_per=100)):
            if term == row.usn.casefold() or term in (row.full_name or "").casefold():
                matches.append(StudentSelection(row.id, row.usn, row.room_id is not None, row.room_number, row.full_name))
                if len(matches) == limit:
                    break
        return matches

    def warden_in_hostel(self, account_id: int, hostel: str) -> bool:
        return self.session.scalar(select(UserAccount.id).where(
            UserAccount.id == account_id, UserAccount.role == "warden",
            UserAccount.is_active.is_(True), UserAccount.hostel_code == hostel,
        )) is not None

    def locked_rooms(self, hostel: str, room_ids: set[int]) -> dict[int, Room]:
        if not room_ids:
            return {}
        query = select(Room).where(Room.hostel_code == hostel, Room.id.in_(room_ids)).order_by(Room.id)
        if self.dialect == "postgresql":
            query = query.with_for_update()
        return {room.id: room for room in self.session.scalars(query)}

    def occupied(self, room_id: int) -> int:
        return self.session.execute(
            select(func.count()).select_from(UserAccount).where(UserAccount.room_id == room_id)
        ).scalar_one()

    def add(self, room: Room) -> None:
        self.session.add(room)
        self.session.flush()

    def page(
        self, hostel: str, *, limit: int, after: RoomPosition | None = None,
        room_type: str | None = None, available_only: bool = False,
        ranked: bool = False, preference: str | None = None, room_id: int | None = None,
        include_legacy: bool = False,
    ) -> list[RoomCount]:
        occupied = (
            select(func.count()).select_from(UserAccount)
            .where(UserAccount.room_id == Room.id).correlate(Room).scalar_subquery()
        )
        free = Room.capacity - occupied
        penalty = case((Room.room_type == preference, 0), else_=1) if ranked and preference else literal(0)
        inverse_free = -free if ranked else literal(0)
        query = select(Room, occupied, penalty, inverse_free).where(Room.hostel_code == hostel)
        if not include_legacy:
            query = query.where(Room.room_number.in_(ROOM_POSITIONS))
        if room_type is not None:
            query = query.where(Room.room_type == room_type)
        if room_id is not None:
            query = query.where(Room.id == room_id)
        if available_only:
            query = query.where(Room.capacity.in_(SHARING_CAPACITIES), free > 0)
        boundary = room_order(after) if after is not None else None
        # Listings, suggestions and cursors all use the same fixed floor and room order.
        # Keep only the requested page (plus the caller's lookahead), with no schema-dependent sort key.
        with self.session.execute(query.execution_options(yield_per=100)) as rows:
            def eligible():
                for room, count, rank, beds in rows:
                    position = (rank, beds, room.room_number, room.id)
                    key = room_order(position)
                    if boundary is None or key > boundary:
                        yield key, RoomCount(room, count, position)

            return [row for _, row in nsmallest(limit, eligible(), key=itemgetter(0))]
