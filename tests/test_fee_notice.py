"""Fee and notice tests to run against disposable SQLite fixtures."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import httpx
import jwt
import pytest
from sqlalchemy import select

from app.core.auth_security import LoginRateLimiter
from app.core.config import get_settings
from app.core.database import build_session_factory
from app.main import create_app
from app.models import FeeLedger, Notice, Room, UserAccount
from app.services.authentication import Identity
from app.services.fees import FeeService
from app.services.hostel_operations import OperationProblem
from app.services.rooms import RoomService

BASE = "http://testserver"
ORIGIN = {"Origin": BASE}
FEES = "/api/v1/fee-assessments"
NOTICES = "/api/v1/notices"
KEY = b"synthetic-fee-test-key-for-disposable-database"
HOSTEL, OTHER = "DEMO-HOSTEL", "OTHER-HOSTEL"


@pytest.fixture
def modules(sqlite_foundation, demo_hash, monkeypatch):
    settings, engine, _ = sqlite_foundation
    codes = f"{HOSTEL},{OTHER}"
    monkeypatch.setenv("HOSTEL_CODES", codes)
    monkeypatch.setenv("DEPARTMENT_CODES", "DEMO-DEPT,OTHER-DEPT")
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    factory = build_session_factory(engine, settings.model_copy(
        update={"hostel_codes": codes, "department_codes": "DEMO-DEPT,OTHER-DEPT"}
    ))
    definitions = {
        "student": ("student", HOSTEL, "DEMO-DEPT"),
        "unallocated": ("student", HOSTEL, "DEMO-DEPT"),
        "foreign": ("student", OTHER, "OTHER-DEPT"),
        "warden": ("warden", HOSTEL, None),
        "outsider": ("warden", OTHER, None),
        "principal": ("principal", None, None),
        "hod": ("hod", None, "DEMO-DEPT"),
    }
    people = {}
    with factory.begin() as db:
        for key, (role, hostel, department) in definitions.items():
            code = "BATCH-" + key.upper()
            fields = {"usn": code} if role == "student" else {"staff_id": code}
            account = UserAccount(role=role, hostel_code=hostel, department_code=department,
                                  full_name="Synthetic " + key, password_hash=demo_hash, **fields)
            db.add(account)
            db.flush()
            people[key] = Identity(account.id, role, hostel, department)
        for key, kind in (("student", "non_attached"), ("unallocated", "attached")):
            account = db.get(UserAccount, people[key].id)
            account.confirmed_room_type = kind
            account.room_type_confirmed_by = people["warden"].id
            account.room_type_confirmed_at = datetime(2026, 6, 1, tzinfo=timezone.utc)
    yield factory, people
    get_settings.cache_clear()


def failure(callback, code):
    with pytest.raises(OperationProblem) as captured:
        callback()
    assert captured.value.code == code


def run_http(check):
    async def run():
        app = create_app()
        async with app.router.lifespan_context(app):
            # These workflows switch roles from one synthetic IP; rate limits have their own suite.
            app.state.login_limiter = LoginRateLimiter(limit=40)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url=BASE) as client:
                await check(client)

    asyncio.run(run())


async def login(client, key, student=False):
    result = await client.post("/api/v1/auth/token", headers=ORIGIN, json={
        "identifier_kind": "usn" if student else "staff_id",
        "identifier": "BATCH-" + key.upper(), "password": "synthetic-test-only",
    })
    assert result.status_code == 200
    return ORIGIN | {"X-CSRF-Token": result.json()["data"]["csrf_token"]}


@pytest.mark.parametrize("capacity", (1, 2, 3))
def test_assessment_uses_bathroom_type_and_survives_transfer(modules, capacity):
    factory, people = modules
    warden, student, unallocated = (people[key] for key in ("warden", "student", "unallocated"))
    rooms = RoomService(factory, KEY)
    fees = FeeService(factory, KEY)
    with factory.begin() as db:
        old = Room(room_number="G1", room_type="non_attached", capacity=capacity, hostel_code=HOSTEL)
        new = Room(room_number="G2", room_type="attached", capacity=capacity, hostel_code=HOSTEL)
        db.add_all((old, new))
        db.flush()
        old_id, new_id = old.id, new.id
        assert db.get(UserAccount, unallocated.id).room_id is None
    rooms.confirm(warden, student.id, room_id=old_id)
    assessed = fees.assess(warden, student.id, 2026)
    without_room = fees.assess(warden, unallocated.id, 2026)
    assert assessed["amount_paise"] == 7_000_000 and without_room["amount_paise"] == 8_000_000
    failure(lambda: fees.assess(warden, student.id, 2026), "ASSESSMENT_EXISTS")
    failure(lambda: fees.assess(people["outsider"], student.id, 2026), "STUDENT_NOT_FOUND")
    failure(lambda: fees.assess(people["outsider"], people["foreign"].id, 2026), "ROOM_TYPE_UNCONFIRMED")
    rooms.confirm(warden, student.id, room_id=new_id, confirmed_room_type="attached")
    with factory() as db:
        assert db.get(UserAccount, student.id).room_id == new_id
        row = db.get(FeeLedger, assessed["id"])
        assert (row.assessed_room_type, row.amount_paise) == ("non_attached", 7_000_000)


def test_fee_partial_full_reference_retry_and_expiry(modules):
    factory, people = modules
    student, warden = people["student"], people["warden"]
    clock = [datetime(2026, 6, 1, tzinfo=timezone.utc)]
    fee = FeeService(factory, KEY, clock=lambda: clock[0])
    item = fee.assess(warden, student.id, 2026)["id"]
    for value in (0, -1, False, 0.5):
        failure(lambda: fee.intent(student, item, value), "INVALID_INPUT")
    failure(lambda: fee.intent(student, item, 7_000_001), "OVERPAYMENT")
    partial = fee.intent(student, item, 1_000_000)
    expired_unused = fee.intent(student, item, 500_000)
    assert partial["qr_image"].startswith("data:image/svg+xml;base64,")
    assert partial["qr_payload"].startswith("HOSTELSPHERE SIMULATED UPI") and "upi://" not in partial["qr_payload"]
    assert fee.history(student, item, 10, None)["data"] == []
    proof = partial["simulation_token"]
    failure(lambda: fee.confirm(student, item, proof, False), "APPROVAL_REQUIRED")
    receipt, created = fee.confirm(student, item, proof, True)
    assert created and receipt["amount_paise"] == 1_000_000 and receipt["simulated"]
    with factory() as db:
        assert db.scalar(select(FeeLedger.amount_paise).where(FeeLedger.id == receipt["id"])) == 1_000_000
    claims = jwt.decode(proof, fee.intent_key, algorithms=["HS256"], options={"verify_exp": False})
    conflicting = jwt.encode(claims | {"paise": 100}, fee.intent_key, algorithm="HS256")
    failure(lambda: fee.confirm(student, item, conflicting, True), "SIMULATION_REF_CONFLICT")
    clock[0] += timedelta(minutes=5)
    assert fee.confirm(student, item, proof, True) == (receipt, False)
    failure(lambda: fee.confirm(student, item, expired_unused["simulation_token"], True), "SIMULATION_EXPIRED")
    assert fee.list(student, None, None, False, "", None, 10, None)["data"][0]["balance_paise"] == 6_000_000
    full = fee.intent(student, item, 6_000_000)
    assert fee.confirm(student, item, full["simulation_token"], True)[1]
    assert fee.list(student, None, None, False, "", None, 10, None)["data"][0]["balance_paise"] == 0
    assert len(fee.history(warden, item, 10, None)["data"]) == 2
    for account in (people["foreign"], people["outsider"]):
        failure(lambda: fee.history(account, item, 10, None), "ASSESSMENT_NOT_FOUND")


def test_competing_payments_cannot_exceed_assessment(modules):
    factory, people = modules
    student = people["student"]
    fee = FeeService(factory, KEY)
    item = fee.assess(people["warden"], student.id, 2026)["id"]
    tokens = [fee.intent(student, item, 5_000_000)["simulation_token"] for _ in range(2)]
    barrier = Barrier(2, timeout=5)

    def confirm(token):
        barrier.wait()
        try:
            assert fee.confirm(student, item, token, True)[1]
            return "created"
        except OperationProblem as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(confirm, tokens)) == ["OVERPAYMENT", "created"]
    rows = fee.history(student, item, 10, None)["data"]
    assert len(rows) == 1 and rows[0]["amount_paise"] == 5_000_000


def test_fee_http_roster_filters_total_and_csrf(modules):
    _, people = modules

    async def check(client):
        warden = await login(client, "warden")
        assert (await client.get("/fees")).status_code == 200
        payload = {"student_id": people["student"].id, "academic_year_start": 2026}
        assert (await client.post(FEES, headers=ORIGIN, json=payload)).status_code == 403
        response = await client.post(FEES, headers=warden, json=payload)
        assert response.status_code == 201
        item = response.json()["data"]["id"]
        roster = FEES + "?roster=true&academic_year_start=2026"
        matching = (await client.get(roster + "&status=unpaid",
                                     headers={"X-Fee-Student-Search": "Synthetic%20student"})).json()
        assert [row["id"] for row in matching["data"]] == [people["student"].id]
        assert matching["summary"] == {"amount_paise": 7_000_000, "paid_paise": 0, "balance_paise": 7_000_000,
                                       "students": {"paid": 0, "partial": 0, "unpaid": 1, "unassessed": 1}}
        names = (await client.get(roster + "&status=unassessed",
                                  headers={"X-Fee-Student-Search": "BATCH-UNALLOC"})).json()["data"]
        assert [row["id"] for row in names] == [people["unallocated"].id]
        student = await login(client, "student", student=True)
        path = FEES + f"/{item}"
        assert (await client.get(roster)).status_code == 403
        assert (await client.post(path + "/payment-intents", headers=ORIGIN, json={"amount_paise": 1})).status_code == 403
        for amount in (0, -1, 1.5, True):
            assert (await client.post(path + "/payment-intents", headers=student,
                                      json={"amount_paise": amount})).status_code == 422
        assert (await client.post(path + "/payment-intents", headers=student,
                                  json={"amount_paise": 7_000_001})).json()["error"]["code"] == "OVERPAYMENT"
        for amount, filter_state in ((1, "partial"), (6_999_999, "paid")):
            student = await login(client, "student", student=True)
            proof = await client.post(path + "/payment-intents", headers=student, json={"amount_paise": amount})
            assert proof.status_code == 201
            confirm = {"simulation_token": proof.json()["data"]["simulation_token"], "confirm": True}
            assert (await client.post(path + "/payments", headers=ORIGIN, json=confirm)).status_code == 403
            assert (await client.post(path + "/payments", headers=student, json=confirm)).status_code == 201
            assert (await client.post(path + "/payments", headers=student, json=confirm)).status_code == 200
            await login(client, "warden")
            results = (await client.get(roster + "&status=" + filter_state)).json()
            assert [row["id"] for row in results["data"]] == [people["student"].id]

    run_http(check)


@pytest.mark.parametrize(("language", "title"), (
    ("en", "Water maintenance"), ("hi", "जल रखरखाव"), ("mr", "पाणी देखभाल"), ("kn", "ನೀರಿನ ನಿರ್ವಹಣೆ"),
))
def test_notice_languages_and_preserved_plain_text(modules, language, title):
    async def check(client):
        headers = await login(client, "warden")
        result = await client.post(NOTICES, headers=headers, json={
            "title": title, "body": "<b>Plain text</b>\nSecond line", "language": language,
        })
        assert result.status_code == 201
        row = result.json()["data"]
        assert (row["title"], row["body"], row["language"]) == (title, "<b>Plain text</b>\nSecond line", language)
        assert row["published_at"] is None and row["approved_at"] is None and not row["ai_assisted"]
        assert (await client.get("/notices")).status_code == 200

    run_http(check)


def test_notice_validation_csrf_revision_and_withdrawal(modules):
    factory, people = modules
    payload = {"title": "Maintenance", "body": "Original text", "language": "en"}
    saved_id = []

    async def check(client):
        warden = await login(client, "warden")
        assert (await client.post(NOTICES, headers=ORIGIN, json=payload)).status_code == 403
        for invalid in ({"language": "fr"}, {"title": " "}, {"body": "x" * 12001}, {"draft_token": "unverified"}):
            assert (await client.post(NOTICES, headers=warden, json=payload | invalid)).status_code == 422
        result = await client.post(NOTICES, headers=warden, json=payload)
        draft = result.json()["data"]
        path = result.headers["Location"]
        saved_id.append(draft["id"])
        await login(client, "student", student=True)
        assert (await client.get(path)).status_code == 404
        assert (await client.get(NOTICES)).json()["data"] == []
        foreign = await login(client, "outsider")
        assert (await client.patch(path, headers=foreign, json={"body": "Foreign"})).status_code == 404
        proof = {"approve": True, "reviewed_digest": draft["reviewed_digest"]}
        assert (await client.post(path + "/publication", headers=foreign, json=proof)).status_code == 404
        warden = await login(client, "warden")
        assert (await client.patch(path, headers=ORIGIN, json={"body": "Changed"})).status_code == 403
        changed = await client.patch(path, headers=warden, json={"body": "Changed"})
        assert changed.status_code == 200
        assert (await client.post(path + "/publication", headers=warden, json=proof)).json()["error"]["code"] == "NOTICE_CHANGED"
        proof["reviewed_digest"] = changed.json()["data"]["reviewed_digest"]
        assert (await client.post(path + "/publication", headers=ORIGIN, json=proof)).status_code == 403
        assert (await client.post(path + "/publication", headers=warden, json=proof | {"approve": False})).status_code == 422
        assert (await client.post(path + "/publication", headers=warden, json=proof)).status_code == 201
        assert (await client.patch(path, headers=warden, json={"body": "Forbidden"})).status_code == 409
        await login(client, "student", student=True)
        active = (await client.get(path)).json()["data"]
        assert active["body"] == "Changed" and active["published_at"] and "reviewed_digest" not in active
        await login(client, "foreign", student=True)
        assert (await client.get(path)).status_code == 404
        warden = await login(client, "warden")
        assert (await client.delete(path + "/publication", headers=ORIGIN)).status_code == 403
        assert (await client.delete(path + "/publication", headers=warden)).status_code == 204
        withdrawn = (await client.get(NOTICES + "?state=withdrawn")).json()["data"]
        assert len(withdrawn) == 1 and withdrawn[0]["withdrawn_at"]
        assert (await client.delete(path + "/publication", headers=warden)).status_code == 204
        await login(client, "student", student=True)
        assert (await client.get(path)).status_code == 404 and (await client.get(NOTICES)).json()["data"] == []

    run_http(check)
    with factory() as db:
        row = db.get(Notice, saved_id[0])
        assert row.author_id == row.approved_by_id == people["warden"].id
        assert row.approved_at <= row.published_at <= row.withdrawn_at and row.body == "Changed"


def test_notice_principal_and_hod_read_only_audience(modules):
    async def check(client):
        async def save(key, title, published):
            headers = await login(client, key)
            result = await client.post(NOTICES, headers=headers, json={"title": title, "body": "Body", "language": "en"})
            assert result.status_code == 201
            data = result.json()["data"]
            path = result.headers["Location"]
            if published:
                assert (await client.post(path + "/publication", headers=headers, json={
                    "approve": True, "reviewed_digest": data["reviewed_digest"],
                })).status_code == 201
            return path

        local = await save("warden", "Local", True)
        foreign = await save("outsider", "Foreign", True)
        draft = await save("warden", "Draft", False)
        for key, expected in (("hod", {"Local"}), ("principal", {"Local", "Foreign"})):
            reader = await login(client, key)
            assert {row["title"] for row in (await client.get(NOTICES)).json()["data"]} == expected
            assert (await client.get(local)).status_code == 200
            assert (await client.get(foreign)).status_code == (404 if key == "hod" else 200)
            assert (await client.get(draft)).status_code == 404
            assert (await client.delete(local + "/publication", headers=reader)).status_code == 403

    run_http(check)
