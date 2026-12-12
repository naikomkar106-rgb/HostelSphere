"""Build presentation-safe dashboard snapshots including administrator totals."""

from app.core.institution import institutional_year
from app.repositories.hostel_settings import AcademicYears
from app.core.room_layout import ROOM_POSITIONS
from app.models.base import utc_now
from app.repositories.dashboard import DashboardRecords
from app.services.hostel_operations import OperationProblem

STATUSES = ("submitted", "acknowledged", "in_progress", "resolved", "reopened")


class DashboardService:
    def __init__(self, sessions, hostels, *, clock=utc_now):
        self.sessions, self.hostels, self.clock = sessions, hostels, clock

    def read(self, actor, year=None):
        if actor.role not in {"student", "warden", "principal", "hod", "admin"} or (
                actor.role in {"student", "warden"} and not actor.hostel_code
                or actor.role == "hod" and not actor.department_code):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        now = self.clock()
        with self.sessions() as session:
            default = institutional_year(now)
            active = AcademicYears(session).years(self.hostels)
            if year is None:
                year = active.get(actor.hostel_code, default)
            records = DashboardRecords(session, actor)
            complaints = records.complaint_counts()
            data = {
                "role": actor.role, "as_of": now,
                "scope": {"hostel_code": actor.hostel_code, "department_code": actor.department_code},
                "academic_year_start": year,
                "active_academic_year": active.get(actor.hostel_code, default) if actor.hostel_code else None,
                "metrics": {status: complaints.get(status, 0) for status in STATUSES},
                "fees": records.fees(year),
            }
            if actor.role == "student":
                self._student(records, data)
            else:
                self._staff(records, actor, data, now)
            if actor.role in {"principal", "admin"}:
                data["departments"] = records.departments()
                data["notices"] = records.notices()
            if actor.role == "admin":
                data["accounts"] = records.account_totals()
        return data

    @staticmethod
    def _student(records, data):
        person = records.profile()
        data.update(profile={"full_name": person.full_name, "usn": person.usn,
                                     "preferred_room_type": person.preferred_room_type,
                                     "confirmed_room_type": person.confirmed_room_type}, room=None,
                    notices=records.notices())
        data["metrics"]["present_records"] = records.attendance_history()
        if person.room_id is not None:
            occupied = records.room_occupancy(person.room_id)
            data["room"] = {"id": person.room_id, "room_number": person.room_number, "room_type": person.room_type,
                            "capacity": person.capacity, "occupied": occupied,
                            "available_beds": max(0, person.capacity - occupied)}

    def _staff(self, records, actor, data, now):
        students = records.student_counts()
        rooms = records.room_counts() if actor.role in {"warden", "principal", "admin"} else {}
        if actor.role == "warden":
            hostels = {actor.hostel_code}
        elif actor.role in {"principal", "admin"}:
            hostels = set(self.hostels) | set(students) | set(rooms)
        else:
            hostels = set(students)
        attendance, occupancy = [], []
        for hostel in sorted(hostels):
            student_count, allocated = students.get(hostel, (0, 0))
            row = {"hostel_code": hostel, "students": student_count, "allocated": allocated,
                   "unallocated": student_count - allocated}
            if actor.role != "hod":
                configured, capacity, occupied = rooms.get(hostel, (0, 0, 0))
                row.update(configured_rooms=configured, unconfigured_rooms=len(ROOM_POSITIONS) - configured,
                           capacity=capacity, occupied=occupied, available_beds=max(0, capacity - occupied))
            occupancy.append(row)
            latest = records.latest_session(hostel, now)
            if latest is not None:
                present = records.present(latest.id)
                active = latest.closed_at is None and latest.closes_at > now
                remaining = student_count - present
                attendance.append({"hostel_code": hostel, "session_id": latest.id, "opened_at": latest.opened_at,
                                   "active": active, "present": present, "absent": 0 if active else remaining,
                                   "pending": remaining if active else 0})
        data.update(occupancy=occupancy, attendance=attendance)
        for key in ("students", "allocated", "unallocated"):
            data["metrics"][key] = sum(row[key] for row in occupancy)
        if actor.role != "hod":
            for key in ("configured_rooms", "unconfigured_rooms", "capacity", "occupied", "available_beds"):
                data["metrics"][key] = sum(row[key] for row in occupancy)
            data["metrics"].update(records.visitors())
        if actor.role == "warden":
            data["notices"] = records.notices()
