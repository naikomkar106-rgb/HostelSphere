"""Attendance verification on disposable SQLite, with a controlled session clock."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import degrees
from threading import Barrier

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import build_session_factory
from app.main import create_app
from app.models import HostelActivity, UserAccount
from app.services import attendance
from app.services.authentication import Identity
from app.services.hostel_operations import OperationProblem

BASE = "http://testserver"
API = "/api/v1/attendance"
HOSTEL = "DEMO-HOSTEL"
OTHER = "OTHER-HOSTEL"
CLOCK_START = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def attendance_fixture(sqlite_foundation, demo_hash, monkeypatch):
    settings, engine, _ = sqlite_foundation
    codes = f"{HOSTEL},{OTHER}"
    departments = "DEMO-DEPT,OTHER-DEPT"
    monkeypatch.setenv("HOSTEL_CODES", codes)
    monkeypatch.setenv("DEPARTMENT_CODES", departments)
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    factory = build_session_factory(engine, settings.model_copy(
        update={"hostel_codes": codes, "department_codes": departments}
    ))
    definitions = {
        "student": ("student", HOSTEL, "DEMO-DEPT"),
        "second": ("student", HOSTEL, "OTHER-DEPT"),
        "outside": ("student", OTHER, "DEMO-DEPT"),
        "warden": ("warden", HOSTEL, None),
        "other_warden": ("warden", OTHER, None),
        "principal": ("principal", None, None),
        "hod": ("hod", None, "DEMO-DEPT"),
    }
    people = {}
    with factory.begin() as session:
        for key, (role, hostel, department) in definitions.items():
            code = "ATT-" + key.upper().replace("_", "-")
            identifiers = {"usn": code} if role == "student" else {"staff_id": code}
            account = UserAccount(role=role, hostel_code=hostel, department_code=department,
                                  password_hash=demo_hash, **identifiers)
            session.add(account)
            session.flush()
            people[key] = Identity(account.id, role, hostel, department)
    monkeypatch.setattr(attendance, "qr_image", lambda token: "data:image/svg+xml;base64,PHN2Zy8+")
    clock = [CLOCK_START]
    key = b"synthetic-attendance-test-key-not-for-production"
    service = attendance.AttendanceService(factory, key, clock=lambda: clock[0])
    yield service, factory, people, clock
    get_settings.cache_clear()


def new_session(service, people):
    return service.start(people["warden"], 15, 100, 0.0, 0.0)["id"]


def qr(service, people, session_id):
    return service.issue(people["warden"], session_id)["qr_token"]


def assert_problem(callback, expected):
    with pytest.raises(OperationProblem) as failure:
        callback()
    assert failure.value.code == expected


def test_session_default_settings_persist_and_close(attendance_fixture):
    service, factory, people, clock = attendance_fixture
    warden, student = people["warden"], people["student"]
    assert_problem(lambda: service.start(warden, 15, 100, None, None), "GEOFENCE_NOT_CONFIGURED")
    assert_problem(lambda: service.start(warden, 15, 100, 91, 0), "GEOFENCE_INVALID")
    session_id = new_session(service, people)
    fresh_instance = attendance.AttendanceService(factory, b"fresh-process-attendance-key-for-test",
                                                  clock=lambda: clock[0])
    session = fresh_instance.sessions_list(student, None, 20, None)["data"][0]
    assert session["id"] == session_id and session["qr_expiry_seconds"] == 60
    assert session["closes_at"] - session["opened_at"] == timedelta(minutes=15)
    assert session["geofence_radius_m"] == 100 and "geofence_latitude" not in session
    assert_problem(lambda: service.close(people["other_warden"], session_id), "ATTENDANCE_NOT_FOUND")
    service.close(warden, session_id)
    assert fresh_instance.sessions_list(student, None, 20, None)["data"] == []
    assert_problem(lambda: service.issue(warden, session_id), "SESSION_CLOSED")


@pytest.mark.parametrize("offset_ms,accepted", [(-1, True), (0, False), (1, False)])
def test_exact_qr_expiry(attendance_fixture, offset_ms, accepted):
    service, _, people, clock = attendance_fixture
    session_id = new_session(service, people)
    token = qr(service, people, session_id)
    clock[0] += timedelta(seconds=60, milliseconds=offset_ms)
    check = lambda: service.check_qr(people["student"], session_id, token, 0, 0)
    if accepted:
        assert check()["method"] == "qr_gps"
    else:
        assert_problem(check, "QR_EXPIRED")


@pytest.mark.parametrize("offset_ms,accepted", [(-1, True), (0, False), (1, False)])
def test_exact_session_expiry_rejects_qr(attendance_fixture, offset_ms, accepted):
    service, _, people, clock = attendance_fixture
    session_id = new_session(service, people)
    clock[0] += timedelta(minutes=14, seconds=59)
    token = qr(service, people, session_id)
    clock[0] += timedelta(seconds=1, milliseconds=offset_ms)
    check = lambda: service.check_qr(people["student"], session_id, token, 0, 0)
    if accepted:
        assert check()["method"] == "qr_gps"
    else:
        assert_problem(check, "SESSION_CLOSED")


@pytest.mark.parametrize("distance,accepted", [(99.999, True), (100, True), (100.001, False)])
def test_geofence_boundary_and_haversine(attendance_fixture, monkeypatch, distance, accepted):
    service, _, people, _ = attendance_fixture
    actual = attendance.distance_metres(0, 0, 0, degrees(distance / attendance.EARTH_RADIUS_METRES))
    assert actual == pytest.approx(distance, abs=1e-9)
    # Isolate the comparison boundary from trigonometric round-off.
    monkeypatch.setattr(attendance, "distance_metres", lambda *coordinates: distance)
    session_id = new_session(service, people)
    token = qr(service, people, session_id)
    check = lambda: service.check_qr(people["student"], session_id, token, 0, 0)
    if accepted:
        assert check()["effective_state"] == "recorded"
    else:
        assert_problem(check, "OUTSIDE_GEOFENCE")


def test_scope_invalid_inputs_and_qr_duplicate(attendance_fixture):
    service, _, people, _ = attendance_fixture
    session_id = new_session(service, people)
    token = qr(service, people, session_id)
    warden, student = people["warden"], people["student"]
    assert_problem(lambda: service.check_qr(student, session_id, token, 0, 181), "LOCATION_INVALID")
    assert_problem(lambda: service.check_qr(student, session_id, "tampered", 0, 0), "QR_INVALID")
    assert_problem(lambda: service.check_qr(people["outside"], session_id, token, 0, 0), "WRONG_HOSTEL")
    assert_problem(lambda: service.check_qr(warden, session_id, token, 0, 0), "ROLE_FORBIDDEN")
    assert service.check_qr(student, session_id, token, 0, 0)["method"] == "qr_gps"
    assert_problem(lambda: service.check_qr(student, session_id, token, 0, 0), "ATTENDANCE_DUPLICATE")


def test_legacy_void_is_read_only_and_roster_remains_scoped(attendance_fixture):
    service, factory, people, _ = attendance_fixture
    session_id = new_session(service, people)
    token = qr(service, people, session_id)
    first = service.check_qr(people["student"], session_id, token, 0, 0)
    service.check_qr(people["second"], session_id, token, 0, 0)
    item_id = first["id"]
    with factory() as db:
        table = HostelActivity.__table__
        original = db.execute(select(table).where(table.c.id == item_id)).one()
    with factory.begin() as db:
        db.add(HostelActivity(kind="correction", hostel_code=HOSTEL, actor_id=people["warden"].id,
                              attendance_id=item_id, correction_effect="void", correction_reason="Historical evidence"))
    roster = service.history(people["warden"], session_id, True, 20, None)
    assert roster["summary"] == {"present": 1, "absent": 0, "pending": 1}
    assert any(row["voided"] and row["recorded_at"] for row in roster["roster"])
    assert next(row for row in roster["data"] if row["id"] == item_id)["effective_state"] == "void"
    with factory() as db:
        assert db.execute(select(table).where(table.c.id == item_id)).one() == original
        audit = db.scalars(select(HostelActivity).where(HostelActivity.attendance_id == item_id)
                           .order_by(HostelActivity.id)).all()
        assert [(event.correction_effect, event.correction_reason) for event in audit] == [
            ("void", "Historical evidence"),
        ]
    assert len(service.history(people["principal"], None, False, 20, None)["data"]) == 2
    assert [row["id"] for row in service.history(people["hod"], None, False, 20, None)["data"]] == [item_id]
    assert service.history(people["outside"], None, False, 20, None)["data"] == []


def test_simultaneous_checkins_commit_only_once(attendance_fixture):
    service, factory, people, _ = attendance_fixture
    session_id = new_session(service, people)
    token = qr(service, people, session_id)
    barrier = Barrier(2, timeout=5)

    def submit(_):
        barrier.wait()
        try:
            service.check_qr(people["student"], session_id, token, 0, 0)
            return "accepted"
        except OperationProblem as failure:
            return failure.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(submit, range(2)))
    assert sorted(outcomes) == ["ATTENDANCE_DUPLICATE", "accepted"]
    with factory() as db:
        rows = db.scalars(select(HostelActivity).where(HostelActivity.session_id == session_id)).all()
        assert len(rows) == 1 and rows[0].student_id == people["student"].id


def test_attendance_routes_enforce_role_csrf_and_bounds(attendance_fixture):
    async def scenario():
        app = create_app()
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url=BASE) as client:
                origin = {"Origin": BASE}

                async def login(kind, identifier):
                    result = await client.post("/api/v1/auth/token", headers=origin, json={
                        "identifier_kind": kind, "identifier": identifier, "password": "synthetic-test-only",
                    })
                    assert result.status_code == 200
                    return origin | {"X-CSRF-Token": result.json()["data"]["csrf_token"]}

                assert (await client.get("/attendance")).status_code == 303
                warden = await login("staff_id", "ATT-WARDEN")
                assert (await client.get("/attendance")).status_code == 200
                assert (await client.post(API + "/sessions", headers=origin, json={})).status_code == 403
                assert (await client.post(API + "/sessions", headers=warden,
                                          json={"latitude": 91, "longitude": 0})).status_code == 422
                result = await client.post(API + "/sessions", headers=warden, json={"latitude": 0, "longitude": 0})
                assert result.status_code == 201
                path = API + "/sessions/" + str(result.json()["data"]["id"])
                proof = await client.post(path + "/qr-token", headers=warden)
                assert proof.status_code == 200
                student = await login("usn", "ATT-STUDENT")
                assert (await client.post(API + "/sessions", headers=student, json={})).status_code == 403
                body = {"qr_token": proof.json()["data"]["qr_token"], "latitude": 0, "longitude": 0}
                assert (await client.post(path + "/check-ins/qr", headers=origin, json=body)).status_code == 403
                assert (await client.post(path + "/check-ins/qr", headers=student, json=body)).status_code == 201
                item = (await client.get(API + "/records")).json()["data"][0]
                assert "latitude" not in item
                warden = await login("staff_id", "ATT-WARDEN")
                assert (await client.post(path + "/qr-token?credential=password", headers=warden)).status_code == 410
                assert (await client.post(path + "/check-ins/password", headers=warden,
                                          json={"student_id": 1, "attendance_password": "retired"})).status_code == 410
                correction = API + f"/records/{item['id']}/corrections"
                assert (await client.post(correction, headers=origin, json={"effect": "void"})).status_code == 403
                assert (await client.post(correction, headers=warden,
                                          json={"effect": "void", "reason": "Retired"})).status_code == 410
                history = (await client.get(API + "/records")).json()["data"]
                assert len(history) == 1 and history[0]["effective_state"] == "recorded"
                assert history[0]["corrections"] == []
    asyncio.run(scenario())
