"""Phase 3.1 contracts on disposable SQLite. No live data is used."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from re import findall
from sqlite3 import SQLITE_BUSY
from threading import Event, local

import httpx
import pytest
from sqlalchemy import event, func, select

from app.core.config import get_settings
from app.core.database import build_session_factory
from app.main import create_app
from app.models import FeeLedger, Room, UserAccount
from app.models.base import utc_now
from app.services.authentication import Identity
from app.services.rooms import RoomProblem, RoomService

HOSTEL = "DEMO-HOSTEL"
OTHER = "OTHER-HOSTEL"
BASE = "http://testserver"
ROOT = "/api/v1"
PASSWORD = "synthetic-test-only"
TOKEN = ROOT + "/auth/token"


@pytest.fixture
def room_fixture(sqlite_foundation, demo_hash, monkeypatch):
    settings, engine, _ = sqlite_foundation
    codes = f"{HOSTEL},{OTHER}"
    monkeypatch.setenv("HOSTEL_CODES", codes)
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    factory = build_session_factory(engine, settings.model_copy(update={"hostel_codes": codes}))
    with factory.begin() as db:
        accounts = {
            "warden": UserAccount(role="warden", staff_id="ROOM-WARDEN", hostel_code=HOSTEL),
            "principal": UserAccount(role="principal", staff_id="ROOM-PRINCIPAL"),
            "hod": UserAccount(role="hod", staff_id="ROOM-HOD", department_code="DEMO-DEPT"),
            "student": UserAccount(role="student", usn="ROOM-STUDENT", hostel_code=HOSTEL,
                                   department_code="DEMO-DEPT"),
            "second": UserAccount(role="student", usn="ROOM-SECOND", hostel_code=HOSTEL,
                                  department_code="DEMO-DEPT"),
            "foreign": UserAccount(role="student", usn="ROOM-FOREIGN", hostel_code=OTHER,
                                   department_code="DEMO-DEPT"),
        }
        for account in accounts.values():
            account.password_hash = demo_hash
            db.add(account)
        external = Room(hostel_code=OTHER, room_number="G1", capacity=3, room_type="attached")
        db.add(external)
        db.flush()
        ids = {key: account.id for key, account in accounts.items()} | {"foreign_room": external.id}
    yield factory, ids
    get_settings.cache_clear()


def run_http(scenario):
    async def invoke():
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=BASE) as client:
                await scenario(client)
    asyncio.run(invoke())


async def sign_in(client, role):
    response = await client.post(TOKEN, headers={"Origin": BASE}, json={
        "identifier_kind": "usn" if role == "student" else "staff_id",
        "identifier": f"ROOM-{role.upper()}", "password": PASSWORD,
    })
    assert response.status_code == 200
    return {"Origin": BASE, "X-CSRF-Token": response.json()["data"]["csrf_token"]}


async def create_room(client, headers, number, capacity=1, room_type="attached"):
    return await client.post(ROOT + "/rooms", headers=headers, json={
        "room_number": number, "capacity": capacity, "room_type": room_type,
    })


def allocation_state(factory, student_id):
    with factory() as db:
        return db.execute(select(
            UserAccount.room_id, UserAccount.preferred_room_type, UserAccount.confirmed_room_type,
            UserAccount.room_type_confirmed_by, UserAccount.room_type_confirmed_at,
        ).where(UserAccount.id == student_id)).one()


def occupancy(factory, room_id):
    with factory() as db:
        capacity = db.scalar(select(Room.capacity).where(Room.id == room_id))
        occupied = db.scalar(select(func.count()).select_from(UserAccount).where(UserAccount.room_id == room_id))
        return occupied, capacity


def test_room_creation_scope_validation_and_duplicate_numbers(room_fixture):
    _, ids = room_fixture

    async def scenario(client):
        assert (await client.get(ROOT + "/rooms")).status_code == 401
        headers = await sign_in(client, "warden")
        assert (await create_room(client, {"Origin": BASE}, "G1")).status_code == 403
        for capacity in (0, -1, True, 1.5, "2", 4, 2**31):
            assert (await create_room(client, headers, "G1", capacity)).status_code == 422
        assert (await create_room(client, headers, "G1", room_type="suite")).status_code == 422
        assert (await create_room(client, headers, "   ")).status_code == 422
        created = await create_room(client, headers, " G1 ")
        assert created.status_code == 201
        room = created.json()["data"]
        assert room["room_number"] == "G1" and room["occupied"] == 0 and room["available_beds"] == 1
        assert (await create_room(client, headers, "G1")).json()["error"]["code"] == "ROOM_NUMBER_EXISTS"
        response = await client.get(ROOT + "/rooms")
        assert [item["id"] for item in response.json()["data"]] == [room["id"]]
        assert (await client.patch(f"{ROOT}/rooms/{ids['foreign_room']}", headers=headers,
                                   json={"capacity": 2})).status_code == 404
    run_http(scenario)


@pytest.mark.parametrize("role", ["student", "principal", "hod"])
def test_room_management_routes_deny_roles_outside_catalogue(room_fixture, role):
    _, ids = room_fixture

    async def scenario(client):
        headers = await sign_in(client, role)
        assert (await client.get(ROOT + "/rooms")).status_code == 403
        assert (await create_room(client, headers, "G2")).status_code == 403
        assert (await client.put(f"{ROOT}/students/{ids['student']}/room", headers=headers,
                                 json={"confirmed_room_type": "attached"})).status_code == 403
        expected = 200 if role == "student" else 403
        response = await client.get(ROOT + "/me/room")
        assert response.status_code == expected
        if role == "student":
            assert response.json() == {"data": {"room": None}}
    run_http(scenario)


def test_ranked_suggestions_signed_pagination_and_no_allocation(room_fixture):
    _, ids = room_fixture
    base = f"{ROOT}/students/{ids['student']}"

    async def scenario(client):
        headers = await sign_in(client, "warden")
        for number, capacity, kind in (("G2", 1, "attached"), ("G1", 1, "attached"),
                                       ("G3", 2, "attached"), ("G4", 3, "non_attached")):
            assert (await create_room(client, headers, number, capacity, kind)).status_code == 201
        response = await client.get(base + "/room-suggestions",
                                    params={"limit": 2, "preferred_room_type": "attached"})
        data = response.json()
        assert [row["room_number"] for row in data["data"]] == ["G3", "G1"]
        cursor = data["page"]["next_cursor"]
        second = await client.get(base + "/room-suggestions", params={
            "limit": 2, "preferred_room_type": "attached", "cursor": cursor,
        })
        assert [row["room_number"] for row in second.json()["data"]] == ["G2", "G4"]
        assert (await client.get(ROOT + "/rooms", params={"limit": 2, "cursor": cursor})).status_code == 422
        foreign = await client.get(f"{ROOT}/students/{ids['foreign']}/room-suggestions")
        assert foreign.status_code == 404
        confirmed = await client.put(base + "/room", headers=headers, json={"confirmed_room_type": "attached"})
        assert confirmed.json()["data"]["room"] is None
        response = await client.get(base + "/room-suggestions", params={"preferred_room_type": "non_attached"})
        assert [row["room_number"] for row in response.json()["data"]] == ["G3", "G1", "G2"]
    run_http(scenario)


@pytest.mark.parametrize("suggestions", [False, True])
def test_floor_room_order_survives_pagination(room_fixture, suggestions):
    _, ids = room_fixture
    path = f"{ROOT}/students/{ids['student']}/room-suggestions" if suggestions else ROOT + "/rooms"

    async def scenario(client):
        headers = await sign_in(client, "warden")
        for number in ("T1", "G10", "S1", "G9", "F1", "G18", "G1"):
            assert (await create_room(client, headers, number)).status_code == 201
        numbers = []
        cursor = None
        for _ in range(4):
            params = {"limit": 2} if cursor is None else {"limit": 2, "cursor": cursor}
            response = await client.get(path, params=params)
            assert response.status_code == 200
            page = response.json()
            numbers.extend(row["room_number"] for row in page["data"])
            cursor = page["page"]["next_cursor"]
        assert cursor is None
        assert numbers == ["G1", "G9", "G10", "G18", "F1", "S1", "T1"]
    run_http(scenario)


def test_confirm_retry_full_room_transfer_and_occupied_room_edits(room_fixture):
    _, ids = room_fixture
    first = f"{ROOT}/students/{ids['student']}/room"
    second = f"{ROOT}/students/{ids['second']}/room"

    async def scenario(client):
        headers = await sign_in(client, "warden")
        room = (await create_room(client, headers, "G1", 2)).json()["data"]["id"]
        other = (await create_room(client, headers, "F1", 1, "non_attached")).json()["data"]["id"]
        patch = f"{ROOT}/rooms/{room}"
        unconfirmed = await client.put(first, headers=headers, json={"room_id": room})
        assert unconfirmed.json()["error"]["code"] == "ROOM_TYPE_UNCONFIRMED"
        wrong_hostel = await client.put(first, headers=headers, json={
            "room_id": ids["foreign_room"], "confirmed_room_type": "attached",
        })
        assert wrong_hostel.status_code == 404
        for path in (first, second, first):
            response = await client.put(path, headers=headers, json={
                "room_id": room, "confirmed_room_type": "attached",
            })
            assert response.status_code == 200
        assert response.json()["data"]["room"]["available_beds"] == 0
        assert (await client.get(f"{ROOT}/students/{ids['student']}/room-suggestions")).json()["data"] == []
        assert (await client.patch(patch, headers=headers, json={"capacity": 1})).json()["error"]["code"] == (
            "CAPACITY_BELOW_OCCUPANCY"
        )
        assert (await client.patch(patch, headers=headers, json={"room_type": "non_attached"})).status_code == 409
        assert (await client.put(first, headers=headers, json={"room_id": other})).json()["error"]["code"] == (
            "ROOM_TYPE_MISMATCH"
        )
        response = await client.put(first, headers=headers, json={
            "room_id": other, "confirmed_room_type": "non_attached",
        })
        assert response.json()["data"]["room"]["id"] == other
        rejected = await client.put(second, headers=headers, json={
            "room_id": other, "confirmed_room_type": "non_attached",
        })
        assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "ROOM_FULL"
        response = await client.patch(patch, headers=headers, json={"capacity": 1})
        assert response.json()["data"]["available_beds"] == 0
        await sign_in(client, "student")
        response = await client.get(ROOT + "/me/room")
        assert response.json()["data"]["room"]["id"] == other
        assert set(response.json()["data"]["room"]) == {
            "id", "room_number", "room_type", "capacity", "occupied", "available_beds",
        }
    run_http(scenario)


def test_final_bed_full_room_and_repeat_preserve_stored_capacity(room_fixture):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-room-test-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    room = service.create(warden, {"room_number": "G1", "capacity": 1, "room_type": "attached"})
    assert occupancy(factory, room.id) == (0, 1)
    state = allocation_state(factory, ids["second"])
    fields = {"room_id": room.id, "confirmed_room_type": "attached"}
    allocated = service.confirm(warden, ids["student"], **fields)
    assert allocated["room"]["available_beds"] == 0
    assert occupancy(factory, room.id) == (1, 1)
    stored = allocation_state(factory, ids["student"])
    assert stored.room_id == room.id

    with pytest.raises(RoomProblem) as blocked:
        service.confirm(warden, ids["second"], **fields)
    assert (blocked.value.status, blocked.value.code) == (409, "ROOM_FULL")
    assert allocation_state(factory, ids["second"]) == state

    retry = service.confirm(warden, ids["student"], **fields)
    assert retry == allocated
    assert allocation_state(factory, ids["student"]) == stored
    assert occupancy(factory, room.id) == (1, 1)


def test_warden_cannot_allocate_student_from_another_hostel(room_fixture):
    factory, ids = room_fixture

    async def scenario(client):
        headers = await sign_in(client, "warden")
        response = await create_room(client, headers, "G1")
        assert response.status_code == 201
        room_id = response.json()["data"]["id"]
        state = allocation_state(factory, ids["foreign"])
        counts = (occupancy(factory, room_id), occupancy(factory, ids["foreign_room"]))
        response = await client.put(f"{ROOT}/students/{ids['foreign']}/room", headers=headers, json={
            "room_id": room_id, "confirmed_room_type": "attached", "preferred_room_type": "attached",
        })
        assert response.status_code == 404 and response.json()["error"]["code"] == "STUDENT_NOT_FOUND"
        assert allocation_state(factory, ids["foreign"]) == state
        assert (occupancy(factory, room_id), occupancy(factory, ids["foreign_room"])) == counts
    run_http(scenario)


def test_cross_type_transfer_leaves_posted_assessment_unchanged(room_fixture):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-room-test-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    previous = service.create(warden, {"room_number": "G1", "capacity": 1, "room_type": "non_attached"})
    attached = service.create(warden, {"room_number": "F1", "capacity": 1, "room_type": "attached"})
    service.confirm(warden, ids["student"], room_id=previous.id, confirmed_room_type="non_attached")
    with factory.begin() as db:
        db.add(FeeLedger(entry_kind="assessment", student_id=ids["student"], hostel_code=HOSTEL,
                         academic_year_start=2026, assessed_room_type="non_attached", amount_paise=7_000_000))

    def ledger():
        with factory() as db:
            table = FeeLedger.__table__
            return db.execute(select(table).where(table.c.student_id == ids["student"]).order_by(
                table.c.id
            )).all()

    assessment = ledger()
    assert len(assessment) == 1 and assessment[0].amount_paise == 7_000_000
    service.edit(warden, previous.id, {"capacity": 2})
    assert ledger() == assessment
    service.confirm(warden, ids["student"], room_id=attached.id, confirmed_room_type="attached")
    current = allocation_state(factory, ids["student"])
    assert current.room_id == attached.id and current.confirmed_room_type == "attached"
    assert ledger() == assessment

    service.edit(warden, previous.id, {"capacity": 1})
    service.confirm(warden, ids["second"], room_id=previous.id, confirmed_room_type="non_attached")
    with pytest.raises(RoomProblem) as blocked:
        service.confirm(warden, ids["student"], room_id=previous.id, confirmed_room_type="non_attached")
    assert (blocked.value.status, blocked.value.code) == (409, "ROOM_FULL")
    assert allocation_state(factory, ids["student"]) == current
    assert ledger() == assessment


def hold_first_write_during_contention(factory, first_operation, second_operation):
    engine = factory.kw["bind"]
    worker = local()
    first_has_lock, second_was_busy, first_finished = Event(), Event(), Event()
    connections = {}

    def before_begin(connection, cursor, statement, parameters, context, executemany):
        if statement != "BEGIN IMMEDIATE":
            return
        side = worker.side
        connections.setdefault(side, connection.connection.driver_connection)
        if side == "second":
            if not second_was_busy.is_set():
                cursor.execute("PRAGMA busy_timeout=0")
            else:
                assert first_finished.wait(5)
                cursor.execute("PRAGMA busy_timeout=5000")

    def after_begin(connection, cursor, statement, parameters, context, executemany):
        if statement == "BEGIN IMMEDIATE" and worker.side == "first":
            first_has_lock.set()
            assert second_was_busy.wait(5), "Second writer never reached the held SQLite write lock"

    def observe_busy(context):
        if context.statement == "BEGIN IMMEDIATE" and worker.side == "second":
            error_code = getattr(context.original_exception, "sqlite_errorcode", 0) or 0
            if (error_code & 255) == SQLITE_BUSY:
                second_was_busy.set()

    def write(side, operation):
        worker.side = side
        try:
            operation()
        except RoomProblem as problem:
            assert problem.status == 409
            return problem.code
        finally:
            if side == "first":
                first_finished.set()
        return "COMMITTED"

    listeners = (
        ("before_cursor_execute", before_begin), ("after_cursor_execute", after_begin), ("handle_error", observe_busy),
    )
    for name, callback in listeners:
        event.listen(engine, name, callback)
    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            first = workers.submit(write, "first", first_operation)
            assert first_has_lock.wait(5)
            second = workers.submit(write, "second", second_operation)
            results = first.result(timeout=10), second.result(timeout=10)
    finally:
        for name, callback in listeners:
            event.remove(engine, name, callback)
    assert second_was_busy.is_set()
    assert connections["first"] is not connections["second"]
    return results


def test_simultaneous_requests_cannot_take_same_last_bed(room_fixture):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-room-concurrency-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    room = service.create(warden, {"room_number": "T18", "capacity": 1, "room_type": "attached"})
    before_loser = allocation_state(factory, ids["second"])

    def allocate(key):
        return service.confirm(warden, ids[key], room_id=room.id, confirmed_room_type="attached")

    assert hold_first_write_during_contention(factory, lambda: allocate("student"),
                                               lambda: allocate("second")) == ("COMMITTED", "ROOM_FULL")
    assert allocation_state(factory, ids["student"]).room_id == room.id
    assert allocation_state(factory, ids["second"]) == before_loser
    assert occupancy(factory, room.id) == (1, 1)


@pytest.mark.parametrize("configuration_first", [True, False])
def test_capacity_change_and_allocation_serialize(room_fixture, configuration_first):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-room-concurrency-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    room = service.create(warden, {"room_number": "S18", "capacity": 2, "room_type": "attached"})
    service.confirm(warden, ids["student"], room_id=room.id, confirmed_room_type="attached")
    before = allocation_state(factory, ids["second"])

    def reduce_capacity():
        service.edit(warden, room.id, {"capacity": 1})

    def allocate():
        service.confirm(warden, ids["second"], room_id=room.id, confirmed_room_type="attached")

    if configuration_first:
        assert hold_first_write_during_contention(factory, reduce_capacity, allocate) == (
            "COMMITTED", "ROOM_FULL",
        )
        assert allocation_state(factory, ids["second"]) == before
        assert occupancy(factory, room.id) == (1, 1)
    else:
        assert hold_first_write_during_contention(factory, allocate, reduce_capacity) == (
            "COMMITTED", "CAPACITY_BELOW_OCCUPANCY",
        )
        assert allocation_state(factory, ids["second"]).room_id == room.id
        assert occupancy(factory, room.id) == (2, 2)


def test_warden_room_page_displays_all_positions_without_creating_rows(room_fixture):
    factory, _ = room_fixture
    expected = [f"{prefix}{number}" for prefix in "GFST" for number in range(1, 19)]

    async def scenario(client):
        signed_out = await client.get("/warden/rooms")
        assert signed_out.status_code == 303 and signed_out.headers["location"] == "/login"
        await sign_in(client, "student")
        assert (await client.get("/warden/rooms")).status_code == 403
        await sign_in(client, "warden")
        home = await client.get("/home/warden")
        assert 'href="http://testserver/warden/rooms"' in home.text
        page = await client.get("/warden/rooms")
        assert page.status_code == 200
        assert findall(r'aria-controls="floor-([GFST])"', page.text) == list("GFST")
        assert findall(r'data-position="([^"]+)"', page.text) == expected
        assert "/static/js/rooms.js" in page.text
        assert (await client.get(ROOT + "/rooms")).json()["data"] == []
        with factory() as db:
            assert db.scalar(select(func.count()).select_from(Room).where(Room.hostel_code == HOSTEL)) == 0
    run_http(scenario)


def test_configuration_boundaries_immutable_labels_and_unconfigured_allocation(room_fixture):
    factory, ids = room_fixture
    student = f"{ROOT}/students/{ids['student']}"

    async def scenario(client):
        headers = await sign_in(client, "warden")
        for number in ("A1", "g1", "G0", "F19", "S01", "T-1", "G", "G1.0"):
            response = await create_room(client, headers, number)
            assert response.status_code == 422
            assert response.json()["error"]["code"] == "INVALID_ROOM_IDENTIFIER"
        for number, capacity, kind in (("G1", 1, "attached"), ("F18", 2, "non_attached"),
                                       ("S1", 3, "attached"), ("T18", 3, "non_attached")):
            response = await create_room(client, headers, number, capacity, kind)
            assert response.status_code == 201
            result = response.json()["data"]
            assert (result["room_number"], result["capacity"], result["room_type"]) == (number, capacity, kind)
        room_id = result["id"]
        immutable = await client.patch(f"{ROOT}/rooms/{room_id}", headers=headers, json={"room_number": "T17"})
        assert immutable.status_code == 409 and immutable.json()["error"]["code"] == "ROOM_IDENTIFIER_FIXED"
        unchanged = await client.patch(f"{ROOT}/rooms/{room_id}", headers=headers, json={"room_number": "T18"})
        assert unchanged.status_code == 200 and unchanged.json()["data"]["room_number"] == "T18"
        for capacity in (0, 4):
            assert (await client.patch(f"{ROOT}/rooms/{room_id}", headers=headers,
                                       json={"capacity": capacity})).status_code == 422
        state = allocation_state(factory, ids["student"])
        response = await client.put(student + "/room", headers=headers, json={
            "room_id": room_id + 1000, "confirmed_room_type": "attached",
        })
        assert response.status_code == 404 and response.json()["error"]["code"] == "ROOM_NOT_FOUND"
        assert allocation_state(factory, ids["student"]) == state
    run_http(scenario)


def test_warden_can_select_hyphenated_usn_and_use_existing_allocation_routes(room_fixture):
    factory, ids = room_fixture
    student_path = f"{ROOT}/students/{ids['student']}"

    async def scenario(client):
        headers = await sign_in(client, "warden")
        room = (await create_room(client, headers, "G1")).json()["data"]
        search = {"X-Student-USN": "ROOM-STUDENT"}
        result = await client.get("/warden/rooms", headers=search)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert findall(r'name="student_id" value="(\d+)"', result.text) == [str(ids["student"])]
        assert "ROOM-STUDENT" in result.text and "Unallocated" in result.text
        assert "Name unavailable" in result.text
        assert allocation_state(factory, ids["student"]).room_id is None
        suggestions = await client.get(student_path + "/room-suggestions",
                                       params={"preferred_room_type": "attached"})
        assert suggestions.status_code == 200
        assert [item["id"] for item in suggestions.json()["data"]] == [room["id"]]
        assert allocation_state(factory, ids["student"]).room_id is None
        payload = {"room_id": room["id"], "confirmed_room_type": "attached"}
        assert (await client.put(student_path + "/room", headers={"Origin": BASE},
                                 json=payload)).status_code == 403
        assert (await client.put(student_path + "/room", headers=headers, json=payload)).status_code == 200
        assert "Allocated to G1" in (await client.get("/warden/rooms", headers=search)).text
    run_http(scenario)


@pytest.mark.parametrize("usn", ["", "---", "ROOM/STUDENT", "X" * 33])
def test_usn_lookup_rejects_invalid_values(room_fixture, usn):
    async def scenario(client):
        await sign_in(client, "warden")
        response = await client.get("/warden/rooms", headers={"X-Student-USN": usn})
        assert response.status_code == 422
        assert 'name="student_id"' not in response.text
    run_http(scenario)


def test_usn_lookup_hides_inactive_staff_unknown_and_cross_hostel_accounts(room_fixture):
    factory, ids = room_fixture
    with factory.begin() as db:
        db.get(UserAccount, ids["second"]).is_active = False
    starting_state = allocation_state(factory, ids["second"])

    async def scenario(client):
        response = await client.get("/warden/rooms", headers={"X-Student-USN": "ROOM-STUDENT"})
        assert response.status_code == 303 and response.headers["location"] == "/login"
        await sign_in(client, "student")
        response = await client.get("/warden/rooms", headers={"X-Student-USN": "ROOM-STUDENT"})
        assert response.status_code == 403
        headers = await sign_in(client, "warden")
        bodies = []
        for usn in ("ROOM-SECOND", "ROOM-WARDEN", "ROOM-UNKNOWN", "ROOM-FOREIGN"):
            response = await client.get("/warden/rooms", headers={"X-Student-USN": usn})
            assert response.status_code == 404
            assert 'name="student_id"' not in response.text
            bodies.append(response.text)
        assert len(set(bodies)) == 1
        inactive = f"{ROOT}/students/{ids['second']}"
        assert (await client.get(inactive + "/room-suggestions")).status_code == 404
        response = await client.put(inactive + "/room", headers=headers, json={"confirmed_room_type": "attached"})
        assert response.status_code == 404
        assert allocation_state(factory, ids["second"]) == starting_state
    run_http(scenario)


def test_hostel_can_configure_exactly_all_72_positions(room_fixture):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-layout-test-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    positions = [f"{prefix}{n}" for prefix in "GFST" for n in range(1, 19)]
    for index, number in enumerate(reversed(positions)):
        service.create(warden, {"room_number": number, "capacity": index % 3 + 1,
                                 "room_type": "attached" if index % 2 else "non_attached"})
    listing = service.list_rooms(warden, limit=100, cursor=None, room_type=None, available_only=False)
    assert [room["room_number"] for room in listing["data"]] == positions
    assert listing["page"]["next_cursor"] is None
    with pytest.raises(RoomProblem) as duplicate:
        service.create(warden, {"room_number": "G1", "capacity": 1, "room_type": "attached"})
    assert duplicate.value.code == "ROOM_NUMBER_EXISTS"


def test_legacy_allocation_remains_readable_but_cannot_receive_new_occupants(room_fixture):
    factory, ids = room_fixture
    service = RoomService(factory, b"synthetic-layout-test-key-not-for-production")
    warden = Identity(ids["warden"], "warden", HOSTEL, None)
    student_identity = Identity(ids["student"], "student", HOSTEL, "DEMO-DEPT")
    with factory.begin() as db:
        legacy = Room(hostel_code=HOSTEL, room_number="A-OLD", capacity=2, room_type="attached")
        db.add(legacy)
        db.flush()
        legacy_id = legacy.id
        student = db.get(UserAccount, ids["student"])
        student.room_id = legacy_id
        student.confirmed_room_type = "attached"
        student.room_type_confirmed_by = ids["warden"]
        student.room_type_confirmed_at = utc_now()
    assert service.own_room(student_identity).id == legacy_id
    assert service.list_rooms(warden, limit=100, cursor=None, room_type=None, available_only=False)["data"] == []
    assert service.suggest(warden, ids["second"], limit=100, cursor=None, preferred_room_type=None)["data"] == []
    with pytest.raises(RoomProblem) as blocked:
        service.confirm(warden, ids["second"], room_id=legacy_id, confirmed_room_type="attached")
    assert (blocked.value.status, blocked.value.code) == (404, "ROOM_NOT_FOUND")
    target = service.create(warden, {"room_number": "G1", "capacity": 1, "room_type": "attached"})
    service.confirm(warden, ids["student"], room_id=target.id)
    assert occupancy(factory, legacy_id) == (0, 2)
    assert occupancy(factory, target.id) == (1, 1)
