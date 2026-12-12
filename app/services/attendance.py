"""Persisted attendance sessions, short-lived proofs and audit-safe check-ins."""

from base64 import urlsafe_b64encode
from datetime import date, datetime, time, timedelta
from hmac import compare_digest, digest
from math import asin, cos, isfinite, radians, sin, sqrt

import jwt
from sqlalchemy.exc import IntegrityError

from app.core.auth_security import LoginRateLimiter
from app.core.qr import qr_image
from app.core.institution import INDIA
from app.repositories.hostel_settings import lock_hostel
from app.models import HostelActivity
from app.models.base import utc_now
from app.repositories.attendance import AttendanceRecords
from app.services.hostel_operations import HostelOperations, OperationProblem

QR_SECONDS = 60
EARTH_RADIUS_METRES = 6_371_000


def coordinates_valid(latitude, longitude):
    return isfinite(latitude) and isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180


def distance_metres(lat1, lon1, lat2, lon2):
    first, second = radians(lat1), radians(lat2)
    component = sin((second - first) / 2)**2 + cos(first) * cos(second) * sin(radians(lon2 - lon1) / 2)**2
    return 2 * EARTH_RADIUS_METRES * asin(sqrt(min(1.0, max(0.0, component))))


def session_open(item, now):
    return item.closed_at is None and item.opened_at <= now < item.closes_at


def session_view(item, show_center=False):
    fields = ("id", "opened_at", "closes_at", "closed_at", "qr_expiry_seconds", "geofence_radius_m")
    if show_center:
        fields += ("geofence_latitude", "geofence_longitude")
    return {name: getattr(item, name) for name in fields}


def attendance_view(item, effect=None, *, staff=False):
    fields = ("id", "session_id", "method", "recorded_at")
    if staff:
        fields += ("student_id",)
    return {name: getattr(item, name) for name in fields} | {
        "effective_state": "void" if effect == "void" else "recorded",
    }


class AttendanceService(HostelOperations):
    records_type = AttendanceRecords

    def __init__(self, sessions, key, *, clock=utc_now):
        super().__init__(sessions, key, b"attendance-cursor/v1")
        self.qr_key = digest(key, b"hostelsphere/attendance-qr/v1", "sha256")
        self.password_key = digest(key, b"hostelsphere/attendance-password/v1", "sha256")
        self.clock = clock
        self.attempts = LoginRateLimiter()

    @staticmethod
    def _event(records, hostel, item_id, kind, *, lock=False):
        item = records.event(hostel, item_id, kind, lock=lock)
        if item is None:
            raise OperationProblem(404, "ATTENDANCE_NOT_FOUND", "Attendance resource not found.")
        return item

    @staticmethod
    def _require_open(item, now):
        if item.closed_at is None and now < item.opened_at:
            raise OperationProblem(409, "SESSION_NOT_STARTED", "This attendance session has not started.")
        if not session_open(item, now):
            raise OperationProblem(409, "SESSION_CLOSED", "This attendance session is closed.")

    @staticmethod
    def _center(item):
        if (item.geofence_latitude is None or item.geofence_longitude is None
                or not coordinates_valid(item.geofence_latitude, item.geofence_longitude)):
            raise OperationProblem(409, "GEOFENCE_NOT_CONFIGURED", "Configure a geofence center first.")
        return item.geofence_latitude, item.geofence_longitude

    def sessions_list(self, actor, state, limit, cursor):
        hostel = self.hostel(actor, "student", "warden")
        if actor.role == "student":
            if state == "closed":
                raise OperationProblem(403, "ROLE_FORBIDDEN", "Students can list active sessions only.")
            state = "open"
        scope = [actor.id, actor.role, hostel, state, limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            rows = self.records_type(db).sessions_page(hostel, self.clock(), state, before, limit + 1)
            return self.page_result([session_view(row, actor.role == "warden") for row in rows], limit, scope)

    def start(self, actor, duration, radius, latitude, longitude, opened_at=None, closes_at=None):
        hostel = self.hostel(actor, "warden")

        def operation(records):
            lock_hostel(records, hostel, 'attendance-schedule')
            lat, lon = latitude, longitude
            if lat is None and lon is None:
                latest = records.latest_center(hostel)
                if latest is None:
                    raise OperationProblem(409, "GEOFENCE_NOT_CONFIGURED", "Set the hostel latitude and longitude.")
                lat, lon = latest.geofence_latitude, latest.geofence_longitude
            if lat is None or lon is None or not coordinates_valid(lat, lon):
                raise OperationProblem(422, "GEOFENCE_INVALID", "Provide a valid pair of coordinates.")
            now = self.clock()
            start = opened_at if opened_at is not None else now
            end = closes_at if closes_at is not None else now + timedelta(minutes=duration)
            if (not 1900 <= start.year < 9999 or not 1900 <= end.year < 9999
                    or end <= now or not timedelta(minutes=1) <= end - start <= timedelta(days=1)
                    or (opened_at is not None and (start.astimezone(INDIA).date() < now.astimezone(INDIA).date()
                        or start.astimezone(INDIA).date() != end.astimezone(INDIA).date()))):
                raise OperationProblem(422, "INVALID_SCHEDULE", "Choose a start and end on the same day, with a future closing time.")
            if records.overlapping(hostel, start, end):
                raise OperationProblem(409, "SCHEDULE_OVERLAP", "An attendance session already overlaps those times.")
            item = records.save(HostelActivity(
                kind="session", hostel_code=hostel, actor_id=actor.id, opened_at=start,
                closes_at=end, qr_expiry_seconds=QR_SECONDS,
                geofence_radius_m=radius, geofence_latitude=lat, geofence_longitude=lon,
            ))
            return session_view(item, True)

        return self.write(actor, operation)

    def close(self, actor, session_id):
        hostel = self.hostel(actor, "warden")

        def operation(records):
            item = self._event(records, hostel, session_id, "session", lock=True)
            now = self.clock()
            if item.closed_at is None and now < item.closes_at:
                item.closed_at = now
            return session_view(item, True)

        return self.write(actor, operation)

    def _password(self, item):
        key = f"{item.id}:{item.opened_at.isoformat()}".encode("ascii")
        return urlsafe_b64encode(digest(self.password_key, key, "sha256")).decode("ascii")[:12]

    def issue(self, actor, session_id, credential, scan_url=None):
        hostel = self.hostel(actor, "warden")
        with self.sessions() as db:
            item = self._event(self.records_type(db), hostel, session_id, "session")
            now = self.clock()
            self._require_open(item, now)
            if credential == "password":
                return {"attendance_password": self._password(item), "expires_at": item.closes_at}
            self._center(item)
            expiry = min(now + timedelta(seconds=QR_SECONDS), item.closes_at)
            token = jwt.encode({"sid": item.id, "hostel": hostel, "exp": expiry.timestamp()},
                               self.qr_key, algorithm="HS256")
        try:
            image = qr_image(scan_url + token if scan_url else token)
        except ModuleNotFoundError:
            raise OperationProblem(503, "QR_RENDER_UNAVAILABLE", "QR generation is not installed.") from None
        return {"qr_token": token, "expires_at": expiry, "qr_image": image}

    def _decode_qr(self, token):
        try:
            claims = jwt.decode(token, self.qr_key, algorithms=["HS256"],
                                options={"require": ["sid", "hostel", "exp"], "verify_exp": False})
            expiry = claims["exp"]
            if (type(claims["sid"]) is not int or not isinstance(claims["hostel"], str)
                    or type(expiry) not in (int, float) or not isfinite(expiry)):
                raise ValueError
        except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
            raise OperationProblem(422, "QR_INVALID", "The QR token is invalid for this session.") from None
        return claims

    def _checkin(self, actor, session_id, student_id, method, verify):
        hostel = self.hostel(actor, "student" if method == "qr_gps" else "warden")

        def operation(records):
            item = self._event(records, hostel, session_id, "session", lock=True)
            now = self.clock()
            self._require_open(item, now)
            if records.host(hostel, student_id) is None:
                raise OperationProblem(404, "STUDENT_NOT_FOUND", "No eligible student matches this ID.")
            verify(item, now)
            if records.checkin(hostel, item.id, student_id) is not None:
                raise OperationProblem(409, "ATTENDANCE_DUPLICATE", "Attendance already exists for this session.")
            record = records.save(HostelActivity(
                kind="attendance", hostel_code=hostel, actor_id=actor.id, student_id=student_id,
                session_id=item.id, method=method, recorded_at=now,
            ))
            return attendance_view(record, staff=actor.role == "warden")

        try:
            return self.write(actor, operation)
        except IntegrityError as error:
            original = error.orig
            if (getattr(getattr(original, "diag", None), "constraint_name", None)
                    == "uq_hostel_activities_session_id_student_id"
                    or str(original) == "UNIQUE constraint failed: hostel_activities.session_id, hostel_activities.student_id"):
                raise OperationProblem(409, "ATTENDANCE_DUPLICATE", "Attendance already exists for this session.") from None
            raise

    def check_qr(self, actor, session_id, token, latitude, longitude):
        if not coordinates_valid(latitude, longitude):
            raise OperationProblem(422, "LOCATION_INVALID", "Provide valid latitude and longitude.")

        hostel = self.hostel(actor, "student")
        claims = self._decode_qr(token)
        if claims["hostel"] != hostel:
            raise OperationProblem(403, "WRONG_HOSTEL", "This attendance QR is for a different hostel.")

        def verify(item, now):
            if claims["sid"] != item.id:
                raise OperationProblem(422, "QR_INVALID", "This QR does not match the selected attendance session.")
            if now.timestamp() >= claims["exp"]:
                raise OperationProblem(410, "QR_EXPIRED", "The QR code expired. Scan the current one.")
            if distance_metres(*self._center(item), latitude, longitude) > item.geofence_radius_m:
                raise OperationProblem(403, "OUTSIDE_GEOFENCE", "The reported location is outside the hostel geofence.")

        return self._checkin(actor, session_id, actor.id, "qr_gps", verify)

    def check_password(self, actor, session_id, student_id, password):
        self.hostel(actor, "warden")
        if self.attempts.retry_after(f"{actor.id}:{session_id}") is not None:
            raise OperationProblem(429, "ATTENDANCE_RATE_LIMITED", "Too many password attempts. Try again later.")

        def verify(item, now):
            if not password.isascii() or not compare_digest(self._password(item), password):
                raise OperationProblem(403, "ATTENDANCE_PASSWORD_INVALID", "The attendance password is invalid.")

        return self._checkin(actor, session_id, student_id, "password", verify)

    def history(self, actor, session_id, roster, limit, cursor):
        if actor.role not in ("student", "warden", "principal", "hod") or (
                actor.role == "hod" and not actor.department_code):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        if actor.role in ("student", "warden"):
            self.hostel(actor, actor.role)
        if roster and (actor.role != "warden" or session_id is None):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "A session roster requires an assigned warden.")
        scope = [actor.id, actor.role, actor.hostel_code, actor.department_code, session_id, roster, limit]
        before = self.page_start(cursor, scope)
        with self.sessions() as db:
            records = self.records_type(db)
            if session_id is not None and actor.role in ("student", "warden"):
                self._event(records, actor.hostel_code, session_id, "session")
            rows = records.history(actor, session_id, before, limit + 1)
            items = []
            for item, effect, usn, name in rows:
                view = attendance_view(item, effect, staff=actor.role == "warden")
                if actor.role == "warden":
                    view.update(usn=usn, full_name=name, corrections=[])
                items.append(view)
            page = self.page_result(items, limit, scope)
            if actor.role == "warden":
                by_id = {row["id"]: row for row in page["data"]}
                for correction in records.corrections(actor.hostel_code, by_id):
                    by_id[correction.attendance_id]["corrections"].append(
                        {"id": correction.id, "effect": correction.correction_effect,
                         "reason": correction.correction_reason, "created_at": correction.created_at}
                    )
            if roster:
                session = self._event(records, actor.hostel_code, session_id, "session")
                closed = session.closed_at is not None or self.clock() >= session.closes_at
                checked = [{"student_id": sid, "usn": usn, "full_name": name,
                            "present": aid is not None and effect != "void",
                            "recorded_at": time if aid is not None and effect != "void" else None}
                           for sid, usn, name, aid, effect, time in records.roster(actor.hostel_code, session_id)]
                present = sum(row["present"] for row in checked)
                remaining = len(checked) - present
                summary = {"present": present, "absent": remaining if closed else 0,
                           "pending": 0 if closed else remaining}
                page.update(roster=checked, summary=summary,
                            closure={**summary, "closed": closed, "total": len(checked),
                                     "percentage": round(100 * present / len(checked), 1) if checked else 0})
            return page

    def daily(self, actor, day: date | None = None):
        now = self.clock()
        day = day or now.astimezone(INDIA).date()
        if not 1900 <= day.year < 9999:
            raise OperationProblem(422, "INVALID_DATE", "Select a valid attendance date.")
        start = datetime.combine(day, time.min, INDIA)
        with self.sessions() as db:
            records = self.records_type(db)
            rows = records.day(actor, start, start + timedelta(days=1), now)
            dates = sorted({value.astimezone(INDIA).date() for value in records.recent_dates(actor)}, reverse=True)
        counts = {status: sum(row["status"] == status for row in rows)
                  for status in ("present", "absent", "pending", "unrecorded")}
        return {"date": day, "available_dates": dates, "department": actor.department_code, "total": len(rows), **counts,
                "percentage": round(100 * counts["present"] / len(rows), 1) if rows else 0,
                "hostels": self.hostel_totals(rows) if actor.role == "principal" else {},
                "students": [] if actor.role == "principal" else rows}

    @staticmethod
    def hostel_totals(rows):
        result = {}
        for row in rows:
            counts = result.setdefault(row["hostel"], dict(total=0, present=0, absent=0, pending=0, unrecorded=0))
            counts["total"] += 1
            counts[row["status"]] += 1
        return result

    def correct(self, actor, attendance_id, effect, reason):
        hostel = self.hostel(actor, "warden")

        def operation(records):
            item = self._event(records, hostel, attendance_id, "attendance", lock=True)
            void = records.latest_effect(item) == "void"
            if void == (effect == "void"):
                raise OperationProblem(409, "CORRECTION_STATE_CONFLICT", "The record already has that effective state.")
            correction = records.save(HostelActivity(
                kind="correction", hostel_code=hostel, actor_id=actor.id, attendance_id=item.id,
                correction_effect=effect, correction_reason=reason,
            ))
            return {"id": correction.id, "attendance_id": item.id, "effect": effect,
                    "created_at": correction.created_at}

        return self.write(actor, operation)
