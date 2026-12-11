"""Complaint and visitor HTTP cases on disposable SQLite fixtures only."""

import asyncio
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.core.auth_security import SESSION_COOKIE
from app.core.config import get_settings
from app.core.database import build_session_factory
from app.main import create_app
from app.models import HostelActivity, Room, UserAccount
from app.models.base import utc_now

BASE = "http://testserver"
COMPLAINTS = "/api/v1/complaints"
VISITS = "/api/v1/visits"
HOSTEL, OTHER = "DEMO-HOSTEL", "OTHER-HOSTEL"


@pytest.fixture
def records_fixture(sqlite_foundation, demo_hash, monkeypatch):
    settings, engine, _ = sqlite_foundation
    codes = f"{HOSTEL},{OTHER}"
    monkeypatch.setenv("HOSTEL_CODES", codes)
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    factory = build_session_factory(engine, settings.model_copy(update={"hostel_codes": codes}))
    with factory.begin() as db:
        subjects = {
            "student": UserAccount(role="student", usn="OPS-STUDENT", full_name="Synthetic Host",
                                   hostel_code=HOSTEL, department_code="DEMO-DEPT"),
            "other_student": UserAccount(role="student", usn="OPS-OTHER-STUDENT",
                                      hostel_code=OTHER, department_code="DEMO-DEPT"),
            "warden": UserAccount(role="warden", staff_id="OPS-WARDEN", hostel_code=HOSTEL),
            "other_warden": UserAccount(role="warden", staff_id="OPS-OTHER-WARDEN", hostel_code=OTHER),
            "hod": UserAccount(role="hod", staff_id="OPS-HOD", department_code="DEMO-DEPT"),
            "principal": UserAccount(role="principal", staff_id="OPS-PRINCIPAL"),
        }
        for subject in subjects.values():
            subject.password_hash = demo_hash
            db.add(subject)
        room = Room(hostel_code=HOSTEL, room_number="G1", capacity=2, room_type="attached")
        db.add(room)
        db.flush()
        account = subjects["student"]
        account.room_id, account.confirmed_room_type = room.id, "attached"
        account.room_type_confirmed_by = subjects["warden"].id
        account.room_type_confirmed_at = utc_now()
        ids = {key: subject.id for key, subject in subjects.items()}
    yield factory, ids
    get_settings.cache_clear()


def run_http(scenario):
    async def invoke():
        app = create_app()
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url=BASE) as client:
                await scenario(client)

    asyncio.run(invoke())


async def sign_in(client, role):
    response = await client.post("/api/v1/auth/token", headers={"Origin": BASE}, json={
        "identifier_kind": "usn" if role.endswith("student") else "staff_id",
        "identifier": "OPS-" + role.upper().replace("_", "-"), "password": "synthetic-test-only",
    })
    assert response.status_code == 200
    return {"Origin": BASE, "X-CSRF-Token": response.json()["data"]["csrf_token"]}


VALID = {"title": "Leaking tap", "description": "Water leaks near the basin.", "category": "plumbing", "priority": "medium"}


def test_complaint_submission_validation_and_csrf(records_fixture):
    async def scenario(client):
        headers = await sign_in(client, "student")
        assert (await client.get("/complaints")).status_code == 200
        assert (await client.post(COMPLAINTS, json=VALID, headers={"Origin": BASE})).status_code == 403
        for fields in ({"title": " "}, {"title": "x" * 201}, {"description": "x" * 4001},
                       {"category": "food"}, {"priority": "urgent"}, {"student_id": 8},
                       {"draft_token": "unverified", "approve_ai": True}):
            assert (await client.post(COMPLAINTS, json=VALID | fields, headers=headers)).status_code == 422
        result = await client.post(COMPLAINTS, headers=headers, json=VALID | {"title": "x" * 200})
        assert result.status_code == 201 and result.json()["data"]["status"] == "submitted"
        assert "student_id" not in result.json()["data"]
        assert (await client.get(result.headers["Location"])).status_code == 200
    run_http(scenario)


def test_complaint_transitions_reopen_cycles_leave_audit_history(records_fixture):
    factory, _ = records_fixture

    async def scenario(client):
        student = await sign_in(client, "student")
        student_cookie = client.cookies.get(SESSION_COOKIE)
        created = await client.post(COMPLAINTS, headers=student, json=VALID)
        assert created.status_code == 201
        item = created.headers["Location"]
        item_id = created.json()["data"]["id"]
        warden = await sign_in(client, "warden")
        warden_cookie = client.cookies.get(SESSION_COOKIE)

        def select_session(cookie):
            client.cookies.clear()
            client.cookies.set(SESSION_COOKIE, cookie)

        async def change(expected, **action):
            return await client.patch(item + "/status", headers=warden, json={"expected_status": expected, **action})

        assert (await change("submitted", status="resolved")).status_code == 409
        for old, new in (("submitted", "acknowledged"), ("acknowledged", "in_progress"), ("in_progress", "resolved")):
            assert (await change(old, status=new)).json()["data"]["status"] == new
        filtered = await client.get(COMPLAINTS, params={"status": "resolved", "category": "plumbing", "priority": "medium"})
        assert [row["id"] for row in filtered.json()["data"]] == [item_id]
        assert (await change("resolved", status="reopened")).status_code == 409

        for index, decision in enumerate(("rejected", "approved"), start=1):
            select_session(student_cookie)
            body = {"reason": f"Follow-up {index}"}
            assert (await client.post(item + "/reopen-requests", headers=student, json=body)).status_code == 201
            assert (await client.post(item + "/reopen-requests", headers=student, json=body)).status_code == 409
            select_session(warden_cookie)
            outcome = await change("resolved", reopen_decision=decision)
            assert outcome.json()["data"]["status"] == ("reopened" if decision == "approved" else "resolved")
        with factory() as db:
            events = db.scalars(select(HostelActivity).where(
                HostelActivity.complaint_id == item_id,
            ).order_by(HostelActivity.id)).all()
            assert [(e.reopen_action, e.reopen_event_reason) for e in events] == [
                ("requested", "Follow-up 1"), ("rejected", "Follow-up 1"),
                ("requested", "Follow-up 2"), ("approved", "Follow-up 2"),
            ]
    run_http(scenario)


def test_complaint_ownership_hostel_and_department_boundaries(records_fixture):
    async def scenario(client):
        student = await sign_in(client, "student")
        item = (await client.post(COMPLAINTS, headers=student, json=VALID)).headers["Location"]
        await sign_in(client, "other_student")
        assert (await client.get(item)).status_code == 404
        outside = await sign_in(client, "other_warden")
        assert (await client.get(COMPLAINTS)).json()["data"] == []
        assert (await client.patch(item + "/status", headers=outside, json={
            "expected_status": "submitted", "status": "acknowledged",
        })).status_code == 404
        for role in ("hod", "principal"):
            await sign_in(client, role)
            assert (await client.get(COMPLAINTS)).status_code == 403
    run_http(scenario)


def visitor(student_id, contact="+91 98765-43210"):
    return {"host_student_id": student_id, "visitor_name": "Synthetic Guest",
            "visitor_contact": contact, "purpose": "Family visit"}


def test_visitor_registration_search_and_duplicate_checkout(records_fixture):
    _, ids = records_fixture

    async def scenario(client):
        headers = await sign_in(client, "warden")
        assert (await client.get("/warden/visitors")).status_code == 200
        lookup = await client.get("/warden/rooms", headers={"X-Student-USN": "OPS-STUDENT"})
        assert lookup.status_code == 200 and "Synthetic Host" in lookup.text and "Allocated to G1" in lookup.text
        assert (await client.post(VISITS, headers={"Origin": BASE}, json=visitor(ids["student"]))).status_code == 403
        for contact in ("1234567890", "+91 987654321", "9876543210x"):
            assert (await client.post(VISITS, headers=headers, json=visitor(ids["student"], contact))).status_code == 422
        assert (await client.post(VISITS, headers=headers, json=visitor(ids["other_student"]))).status_code == 404
        started = await client.post(VISITS, headers=headers, json=visitor(ids["student"]))
        assert started.status_code == 201
        item = started.json()["data"]
        assert item["host_usn"] == "OPS-STUDENT" and item["host_room"] == "G1"
        assert item["visitor_contact"] == "******3210" and item["exit_at"] is None
        found = await client.get(VISITS, params={"state": "open"}, headers={"X-Visit-Search": "Synthetic%20Guest"})
        assert [row["id"] for row in found.json()["data"]] == [item["id"]]
        checkout = f"{VISITS}/{item['id']}/checkout"
        assert (await client.put(checkout, headers=headers, json={})).json()["data"]["exit_at"] is not None
        assert (await client.put(checkout, headers=headers, json={})).status_code == 409
        assert (await client.get(VISITS, params={"state": "open"})).json()["data"] == []
        assert (await client.get(VISITS, params={"state": "closed"})).json()["data"][0]["id"] == item["id"]
    run_http(scenario)


def test_visitor_correction_preserves_source_and_checks_hostel(records_fixture):
    factory, ids = records_fixture

    async def scenario(client):
        local = await sign_in(client, "warden")
        item = (await client.post(VISITS, headers=local, json=visitor(ids["student"]))).json()["data"]
        checkout = f"{VISITS}/{item['id']}/checkout"
        foreign = await sign_in(client, "other_warden")
        assert (await client.put(checkout, headers=foreign, json={})).status_code == 404
        assert (await client.get(VISITS)).json()["data"] == []
        local = await sign_in(client, "warden")
        earlier = datetime.fromisoformat(item["entry_at"]) - timedelta(seconds=1)
        assert (await client.put(checkout, headers=local, json={"exit_at": item["entry_at"]})).status_code == 422
        invalid = {"exit_at": earlier.isoformat(), "correction_reason": "Missed desk record"}
        assert (await client.put(checkout, headers=local, json=invalid)).status_code == 422
        body = invalid | {"exit_at": item["entry_at"]}
        corrected = await client.put(checkout, headers=local, json=body)
        assert corrected.status_code == 200
        assert corrected.json()["data"]["corrected_by"] == ids["warden"]
        assert (await client.put(checkout, headers=local, json=body)).status_code == 409
        with factory() as db:
            source = db.get(HostelActivity, item["id"])
            audit = db.scalar(select(HostelActivity).where(HostelActivity.visit_id == source.id))
            assert source.exit_at is None
            assert audit.kind == "visit_checkout_correction" and audit.exit_at == source.entry_at
            assert audit.correction_reason == body["correction_reason"]
    run_http(scenario)
