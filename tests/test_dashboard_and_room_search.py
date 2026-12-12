"""Dashboard aggregates and room lookup on disposable SQLite."""

import asyncio
from datetime import timedelta
from urllib.parse import quote

import httpx
import pytest

from app.core.config import get_settings
from app.core.database import build_session_factory
from app.main import create_app
from app.models import Complaint, FeeLedger, HostelActivity, Notice, Room, UserAccount
from app.models.base import utc_now

BASE = "http://testserver"
HOSTEL, OTHER = "DEMO-HOSTEL", "OTHER-HOSTEL"
DEPT, ELSEWHERE = "DEMO-DEPT", "OTHER-DEPT"
DASHBOARD = "/api/v1/dashboard?academic_year_start=2026"


@pytest.fixture
def dashboard_fixture(sqlite_foundation, demo_hash, monkeypatch):
    settings, engine, _ = sqlite_foundation
    codes = f"{HOSTEL},{OTHER}"
    departments = f"{DEPT},{ELSEWHERE}"
    monkeypatch.setenv("HOSTEL_CODES", codes)
    monkeypatch.setenv("DEPARTMENT_CODES", departments)
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    factory = build_session_factory(engine, settings.model_copy(
        update={"hostel_codes": codes, "department_codes": departments}))
    people = {}
    with factory.begin() as db:
        definitions = {
            "student": ("student", HOSTEL, DEPT, "Synthetic Élodie", True),
            "second": ("student", HOSTEL, ELSEWHERE, "Synthetic Elodie Other", True),
            "foreign": ("student", OTHER, ELSEWHERE, "Synthetic Élodie Foreign", True),
            "inactive": ("student", HOSTEL, DEPT, "Synthetic Élodie Inactive", False),
            "warden": ("warden", HOSTEL, None, "Synthetic Warden", True),
            "other": ("warden", OTHER, None, "Synthetic Other Warden", True),
            "principal": ("principal", None, None, "Synthetic Principal", True),
            "hod": ("hod", None, DEPT, "Synthetic HOD", True),
        }
        for key, (role, hostel, department, name, active) in definitions.items():
            identifier = {"usn" if role == "student" else "staff_id": "DASH-" + key.upper()}
            person = UserAccount(role=role, hostel_code=hostel, department_code=department, full_name=name,
                                 is_active=active, password_hash=demo_hash, **identifier)
            db.add(person)
            db.flush()
            people[key] = person.id
    yield factory, people
    get_settings.cache_clear()


def run_http(check):
    async def run():
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=BASE) as client:
                await check(client)

    asyncio.run(run())


async def login(client, role, student=False):
    reply = await client.post("/api/v1/auth/token", headers={"Origin": BASE}, json={
        "identifier_kind": "usn" if student else "staff_id", "identifier": "DASH-" + role.upper(),
        "password": "synthetic-test-only",
    })
    assert reply.status_code == 200


def test_room_search_multiple_partial_unicode_and_scope(dashboard_fixture):
    factory, ids = dashboard_fixture
    with factory.begin() as db:
        room = Room(room_number="G1", hostel_code=HOSTEL, room_type="attached", capacity=2)
        db.add(room)
        db.flush()
        person = db.get(UserAccount, ids["student"])
        person.room_id, person.confirmed_room_type = room.id, "attached"
        person.room_type_confirmed_at, person.room_type_confirmed_by = utc_now(), ids["warden"]

    async def check(client):
        await login(client, "warden")
        for term, count in (("sYnTheTic", 2), ("ÉLODIE", 1), ("Synthetic ÉLODIE", 1), ("dash-student", 1)):
            reply = await client.get("/warden/rooms", headers={"X-Student-Search": quote(term)})
            assert reply.status_code == 200
            assert reply.text.count('name="student_id"') == count
            assert "Allocated to G1" in reply.text
            assert "Élodie Foreign" not in reply.text and "Élodie Inactive" not in reply.text
        exact = await client.get("/warden/rooms", headers={"X-Student-USN": "DASH-STUDENT"})
        assert exact.status_code == 200 and "DASH-STUDENT" in exact.text
        empty = await client.get("/warden/rooms", headers={"X-Student-Search": "%20"})
        assert empty.status_code == 422 and 'name="student_id"' not in empty.text
        unmatched = await client.get("/warden/rooms", headers={"X-Student-Search": "Unknown"})
        assert unmatched.status_code == 200 and "No active student" in unmatched.text
        invalid = await client.get("/warden/rooms", headers={"X-Student-Search": "%FF"})
        assert invalid.status_code == 422
        await login(client, "student", student=True)
        assert (await client.get("/warden/rooms", headers={"X-Student-Search": "Synthetic"})).status_code == 403

    run_http(check)


def test_empty_dashboard_and_authentication(dashboard_fixture):
    async def check(client):
        assert (await client.get(DASHBOARD)).status_code == 401
        await login(client, "student", student=True)
        reply = await client.get(DASHBOARD)
        assert reply.status_code == 200
        row = reply.json()["data"]
        assert row["room"] is None and row["profile"]["usn"] == "DASH-STUDENT"
        assert row["fees"]["outstanding_paise"] == row["metrics"]["present_records"] == 0
        assert row["notices"] == []
        assert (await client.get("/api/v1/dashboard?academic_year_start=0")).status_code == 422
        await login(client, "warden")
        row = (await client.get(DASHBOARD)).json()["data"]
        assert row["attendance"] == [] and row["metrics"]["unconfigured_rooms"] == 72
        assert row["metrics"]["active_visitors"] == row["metrics"]["capacity"] == 0

    run_http(check)


def test_dashboard_aggregates_and_role_boundaries(dashboard_fixture):
    factory, ids = dashboard_fixture
    now = utc_now()
    with factory.begin() as db:
        for hostel, student, owner, capacity in ((HOSTEL, "student", "warden", 2), (OTHER, "foreign", "other", 3)):
            room = Room(room_number="G1", hostel_code=hostel, room_type="attached", capacity=capacity)
            db.add(room)
            db.flush()
            person = db.get(UserAccount, ids[student])
            person.room_id, person.confirmed_room_type = room.id, "attached"
            person.room_type_confirmed_at, person.room_type_confirmed_by = now, ids[owner]
            db.add(Complaint(student_id=person.id, hostel_code=hostel, title="Synthetic leak", description="Tap leaks.",
                             category="plumbing", priority="low", status="submitted", ai_assisted=False))
            assessment = FeeLedger(entry_kind="assessment", student_id=person.id, hostel_code=hostel,
                                   academic_year_start=2026, assessed_room_type="attached", amount_paise=8_000_000)
            db.add(assessment)
            db.flush()
            db.add(FeeLedger(entry_kind="payment", student_id=person.id, hostel_code=hostel,
                             assessment_id=assessment.id, amount_paise=1_000_000, simulation_ref=student))
            visit = HostelActivity(kind="visit", hostel_code=hostel, student_id=person.id, actor_id=ids[owner],
                                   visitor_name="Synthetic visitor", visitor_contact="9999900000",
                                   visit_purpose="Synthetic test", entry_at=now - timedelta(minutes=2))
            session = HostelActivity(kind="session", hostel_code=hostel, actor_id=ids[owner],
                                      opened_at=now - timedelta(minutes=2), closes_at=now + timedelta(minutes=10),
                                      qr_expiry_seconds=60, geofence_radius_m=100)
            db.add_all((visit, session))
            db.flush()
            attendance = HostelActivity(kind="attendance", hostel_code=hostel, actor_id=person.id,
                                        student_id=person.id, session_id=session.id, recorded_at=now, method="qr_gps")
            db.add(attendance)
            db.flush()
            if hostel == OTHER:
                db.add(HostelActivity(kind="correction", hostel_code=hostel, actor_id=ids[owner],
                                      attendance_id=attendance.id, correction_effect="void", correction_reason="Synthetic"))
                db.add(HostelActivity(kind="visit_checkout_correction", hostel_code=hostel, actor_id=ids[owner],
                                      visit_id=visit.id, corrected_by=ids[owner], corrected_at=now,
                                      exit_at=now, correction_reason="Synthetic"))
            db.add_all((Notice(title="Published " + hostel, body="Synthetic", hostel_code=hostel,
                               author_id=ids[owner], language="en", ai_assisted=False,
                               approved_by_id=ids[owner], approved_at=now, published_at=now),
                        Notice(title="Draft " + hostel, body="Synthetic", hostel_code=hostel,
                               author_id=ids[owner], language="en", ai_assisted=False)))

    async def check(client):
        for role in ("student", "warden", "principal", "hod"):
            await login(client, role, student=role == "student")
            result = await client.get(DASHBOARD)
            assert result.status_code == 200
            row = result.json()["data"]
            assert row["role"] == role
            assert row["fees"]["paid_paise"] == (2_000_000 if role == "principal" else 1_000_000)
            assert row["fees"]["outstanding_paise"] == (14_000_000 if role == "principal" else 7_000_000)
            assert row["metrics"]["submitted"] == (2 if role == "principal" else 1)
            if role == "student":
                assert row["room"]["room_number"] == "G1" and row["room"]["available_beds"] == 1
                assert row["metrics"]["present_records"] == 1
                assert [notice["title"] for notice in row["notices"]] == ["Published " + HOSTEL]
            elif role == "warden":
                assert row["metrics"]["students"] == 2 and row["metrics"]["occupied"] == 1
                assert row["metrics"]["unconfigured_rooms"] == 71 and row["metrics"]["capacity"] == 2
                assert row["metrics"]["active_visitors"] == 1
                assert [(entry["present"], entry["absent"], entry["pending"]) for entry in row["attendance"]] == [(1, 0, 1)]
                assert len(row["notices"]) == 2
            elif role == "principal":
                assert row["metrics"]["students"] == 3 and row["metrics"]["capacity"] == 5
                assert row["metrics"]["active_visitors"] == 1 and row["metrics"]["recorded_visits"] == 2
                assert [(entry["present"], entry["absent"], entry["pending"]) for entry in row["attendance"]] == [(1, 0, 1), (0, 0, 1)]
                assert len(row["occupancy"]) == 2 and "profile" not in row
            else:
                assert row["metrics"]["students"] == row["metrics"]["allocated"] == 1
                assert not {"capacity", "active_visitors"} & row["metrics"].keys()
                assert len(row["occupancy"]) == 1 and "capacity" not in row["occupancy"][0]
                assert [(entry["present"], entry["absent"]) for entry in row["attendance"]] == [(1, 0)]
                assert "profile" not in row and "notices" not in row

    run_http(check)
