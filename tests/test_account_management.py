"""Isolated account-management contracts and migration evidence."""

import asyncio
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import bcrypt
import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app import provision_admin
from app.core.config import Settings, get_settings
from app.core.database import build_engine, SCHEMA_REVISION
from app.main import create_app
from app.models import AccountAudit, UserAccount
from app.services.account_management import AccountManagement, hash_password
from app.services.authentication import AuthenticationService
from app.services.hostel_operations import OperationProblem

BASE = "http://testserver"
API = "/api/v1"
ORIGIN = {"Origin": BASE}
SAMPLE = "synthetic-test-only"
NEW_SAMPLE = "replacement-test-only"
ROOT = Path(__file__).resolve().parents[1]


def registration(role="student", identifier="SAMPLE-USN", email="SAMPLE@example.test", **extras):
    return dict(role=role, identifier=identifier, email=email, full_name="Sample Person", password=SAMPLE,
                confirmation=SAMPLE, **extras)


@pytest.fixture
def accounts(sqlite_foundation, demo_hash, monkeypatch):
    _, _, factory = sqlite_foundation
    monkeypatch.setenv("HOSTEL_CODES", "DEMO-HOSTEL,OTHER-HOSTEL")
    get_settings.cache_clear()
    settings = get_settings()
    service = AccountManagement(factory, settings.hostels, settings.departments)
    root_id = service.bootstrap(identifier="SAMPLE-ADMIN", full_name="Sample Admin", email="admin@example.test",
                                password=SAMPLE, confirmation=SAMPLE)
    with factory.begin() as db:
        warden = UserAccount(role="warden", staff_id="SAMPLE-WARDEN", email="warden@example.test",
                             hostel_code="DEMO-HOSTEL", password_hash=demo_hash)
        db.add(warden)
        db.flush()
        ids = {"admin": root_id, "warden": warden.id}

    def scenario(callback):
        async def run():
            app = create_app()
            async with app.router.lifespan_context(app):
                admin_transport = httpx.ASGITransport(app=app, client=("192.0.2.1", 10000))
                other_transport = httpx.ASGITransport(app=app, client=("192.0.2.2", 10001))
                async with httpx.AsyncClient(transport=admin_transport, base_url=BASE) as admin, \
                           httpx.AsyncClient(transport=other_transport, base_url=BASE) as person:
                    await callback(admin, person, app)
        asyncio.run(run())

    yield scenario, factory, ids, service
    get_settings.cache_clear()


async def login(client, kind, identifier, *, password=SAMPLE, expected=200):
    outcome = await client.post(API + "/auth/token", headers=ORIGIN,
                                json={"identifier_kind": kind, "identifier": identifier, "password": password})
    assert outcome.status_code == expected, outcome.json()
    return {**ORIGIN, "X-CSRF-Token": outcome.json()["data"]["csrf_token"]} if expected == 200 else outcome


def test_cli_bootstrap_is_explicit_private_and_once(sqlite_foundation, monkeypatch, capsys):
    _, _, factory = sqlite_foundation
    monkeypatch.setattr(sys, "argv", ["provision_admin", "--from-environment"])
    answers = iter(("PROVISION ADMIN", "Sample Operator", "operator@example.test", "SAMPLE-OP"))
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(provision_admin, "getpass", lambda prompt: SAMPLE)
    assert provision_admin.main() == 0
    stdout = capsys.readouterr().out
    assert "sqlite" in stdout and "Administrator account created." in stdout
    assert SAMPLE not in stdout and "operator@example.test" not in stdout
    with factory() as db:
        row = db.scalar(sa.select(UserAccount))
        assert bcrypt.checkpw(SAMPLE.encode(), row.password_hash.encode())
        audit = db.scalar(sa.select(AccountAudit))
        assert (audit.actor_id, audit.target_id, audit.action) == (None, row.id, "bootstrap")
    answers = iter(("PROVISION ADMIN", "Another Operator", "second@example.test", "SAMPLE-OP-2"))
    assert provision_admin.main() == 1
    with factory() as db:
        assert len(db.scalars(sa.select(UserAccount)).all()) == 1


def test_admin_explicit_hostel_dashboard_and_authorization(accounts):
    run, _, _, _ = accounts

    async def check(admin, warden, app):
        csrf = await login(admin, "admin", "ADMIN@EXAMPLE.TEST")
        await login(warden, "staff_id", "SAMPLE-WARDEN")
        dashboard = (await admin.get(API + "/dashboard")).json()["data"]["accounts"]
        assert dashboard == dict(total=2, active=2, inactive=0, admin=1, warden=1, student=0, hod=0, principal=0)
        assert (await admin.get(API + "/rooms")).json()["error"]["code"] == "INVALID_HOSTEL_SCOPE"
        assert (await admin.get(API + "/notices?hostel=UNAVAILABLE")).status_code == 422
        for route in ("/attendance/sessions", "/visits", "/complaints", "/fee-assessments", "/notices"):
            result = await admin.get(API + route + "?hostel=OTHER-HOSTEL")
            assert result.status_code == 200, route
        draft = {"title": "Sample campus notice", "body": "An example operational update.", "language": "en"}
        draft_response = await admin.post(API + "/notices?hostel=OTHER-HOSTEL", headers=csrf, json=draft)
        assert draft_response.status_code == 201
        item = draft_response.json()["data"]
        assert (await admin.get(API + f"/notices/{item['id']}?hostel=DEMO-HOSTEL")).status_code == 404
        assert (await admin.post(API + f"/notices/{item['id']}/publication?hostel=OTHER-HOSTEL",
                                 headers=csrf, json={"approve": False, "reviewed_digest": item["reviewed_digest"]}
                                 )).status_code == 422
        assert (await admin.get(API + "/rooms?hostel=OTHER-HOSTEL",
                                headers={"X-Hostel-Code": "DEMO-HOSTEL"})).status_code == 422
        room = {"room_number": "G4", "room_type": "attached", "capacity": 2}
        response = await admin.post(API + "/rooms?hostel=OTHER-HOSTEL", headers=csrf, json=room)
        assert response.status_code == 201
        assert not (await warden.get(API + "/rooms?hostel=OTHER-HOSTEL")).json()["data"]
        assert (await warden.get(API + "/accounts")).status_code == 403
        assert (await admin.post(API + "/rooms?hostel=DEMO-HOSTEL", headers=ORIGIN, json=room)).status_code == 403
        assert (await admin.get(API + "/me/room")).status_code == 403
        assert sum(len(path) for path in app.openapi()["paths"].values()) == 51
    run(check)


def test_warden_registration_email_login_and_privilege_restrictions(accounts):
    run, factory, ids, _ = accounts

    async def check(admin, warden, app):
        auth = await login(warden, "staff_id", "WARDEN@EXAMPLE.TEST")
        data = registration(department_code="DEMO-DEPT")
        assert (await warden.post(API + "/accounts", headers=ORIGIN, json=data)).status_code == 403
        assert (await warden.post(API + "/accounts", headers=auth,
                                  json=data | {"hostel_code": "OTHER-HOSTEL"})).status_code == 403
        assert (await warden.post(API + "/accounts", headers=auth,
                                  json=data | {"role": "hod"})).status_code == 403
        result = await warden.post(API + "/accounts", headers=auth, json=data)
        assert result.status_code == 201
        student = result.json()["data"]
        assert student["email"] == "sample@example.test" and student["hostel_code"] == "DEMO-HOSTEL"
        assert (await warden.patch(API + f"/accounts/{student['id']}", headers=auth,
                                   json={"role": "admin"})).status_code == 403
        assert (await warden.put(API + f"/accounts/{student['id']}/password", headers=auth,
                                 json={"password": SAMPLE, "confirmation": SAMPLE})).status_code == 403
        for changes in ({"identifier": "OTHER-USN", "email": "sample@EXAMPLE.TEST"},
                        {"email": "other@example.test", "identifier": "sample-usn"}):
            duplicate = await warden.post(API + "/accounts", headers=auth, json=data | changes)
            assert duplicate.status_code == 409
        for identifier in ("SAMPLE-USN", "SAMPLE@EXAMPLE.TEST"):
            await login(admin, "usn", identifier)
            assert (await admin.get(API + "/auth/me")).json()["data"]["id"] == student["id"]
        with factory() as db:
            row = db.get(UserAccount, student["id"])
            assert row.room_id is None and bcrypt.checkpw(SAMPLE.encode(), row.password_hash.encode())
            audit = db.scalar(sa.select(AccountAudit).where(AccountAudit.target_id == row.id))
            assert audit.actor_id == ids["warden"] and audit.action == "create"
            assert "email" not in audit.details and "password" not in audit.details
    run(check)


def test_legacy_email_ambiguity_is_generic(accounts, demo_hash):
    run, factory, _, _ = accounts
    with factory.begin() as db:
        db.add_all([
            UserAccount(role="principal", staff_id="legacy@example.test", password_hash=demo_hash),
            UserAccount(role="principal", staff_id="LEGACY-ID", email="legacy@example.test",
                        password_hash=demo_hash),
        ])

    async def check(admin, staff, app):
        denied = await login(staff, "staff_id", "legacy@example.test", expected=401)
        assert denied.json()["error"]["message"] == "Invalid login credentials."
        await login(staff, "staff_id", "LEGACY-ID")
        assert (await staff.get(API + "/auth/me")).json()["data"]["role"] == "principal"

    run(check)


def test_admin_edit_reset_password_and_revokes_sessions(accounts):
    run, factory, ids, _ = accounts

    async def check(admin, person, app):
        headers = await login(admin, "admin", "SAMPLE-ADMIN")
        result = await admin.post(API + "/accounts", headers=headers,
                                  json=registration("principal", "NEW-STAFF", "staff@example.test"))
        assert result.status_code == 201
        target = result.json()["data"]["id"]
        path = API + f"/accounts/{target}"
        assert (await admin.get(API + "/accounts?role=principal", headers={
            "X-Account-Search": "STAFF%40EXAMPLE.TEST"})).json()["data"][0]["id"] == target
        await login(person, "staff_id", "NEW-STAFF")
        assert (await person.get(API + "/auth/me")).status_code == 200
        assert (await admin.patch(path, headers=headers, json={"is_active": False})).status_code == 200
        assert (await person.get(API + "/auth/me")).status_code == 401
        assert (await admin.patch(path, headers=headers, json={"is_active": True})).status_code == 200
        assert (await person.get(API + "/auth/me")).status_code == 401
        await login(person, "staff_id", "staff@example.test")
        assert (await admin.patch(path, headers=headers, json={"role": "hod", "department_code": "DEMO-DEPT"})).status_code == 200
        assert (await person.get(API + "/auth/me")).status_code == 401
        await login(person, "staff_id", "staff@example.test")
        credentials = {"password": NEW_SAMPLE, "confirmation": NEW_SAMPLE, "administrator_password": SAMPLE}
        assert (await admin.put(path + "/password", headers=headers, json=credentials)).status_code == 204
        assert (await person.get(API + "/auth/me")).status_code == 401
        denied = await login(person, "staff_id", "staff@example.test", expected=401)
        assert denied.json()["error"]["message"] == "Invalid login credentials."
        proof = await login(person, "staff_id", "staff@example.test", password=NEW_SAMPLE)
        reset = {"current_password": "wrong value", "password": SAMPLE, "confirmation": SAMPLE}
        assert (await person.put(API + "/auth/password", headers=proof, json=reset)).status_code == 403
        assert (await person.get(API + "/auth/me")).status_code == 200
        assert (await person.put(API + "/auth/password", headers=proof,
                                 json=reset | {"current_password": NEW_SAMPLE})).status_code == 204
        assert (await person.get(API + "/auth/me")).status_code == 401
        lockout = await admin.patch(API + f"/accounts/{ids['admin']}", headers=headers, json={"is_active": False})
        assert lockout.status_code == 409 and lockout.json()["error"]["code"] == "LAST_ACTIVE_ADMIN"
        demotion = await admin.patch(API + f"/accounts/{ids['admin']}", headers=headers, json={"role": "principal"})
        assert demotion.status_code == 409 and demotion.json()["error"]["code"] == "LAST_ACTIVE_ADMIN"
        with factory() as db:
            actions = db.scalars(sa.select(AccountAudit.action).where(AccountAudit.target_id == target)
                                 .order_by(AccountAudit.id)).all()
            assert actions == ["create", "edit", "edit", "edit", "reset", "password_change"]
    run(check)


def test_admin_changes_preserve_history_and_last_admin_concurrently(accounts, demo_hash):
    _, factory, ids, service = accounts
    auth = AuthenticationService(factory)
    admin = auth.current_identity(ids["admin"])
    with factory.begin() as db:
        other = UserAccount(role="admin", staff_id="BACKUP-OP", password_hash=demo_hash)
        student = UserAccount(role="student", usn="PROTECTED-STUDENT", password_hash=demo_hash,
                              hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT",
                              confirmed_room_type="attached", room_type_confirmed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                              room_type_confirmed_by=ids["warden"])
        db.add_all([other, student])
        db.flush()
        other_id, student_id = other.id, student.id
    with pytest.raises(OperationProblem, match="Existing allocations or records"):
        service.update(admin, student_id, {"hostel_code": "OTHER-HOSTEL"})
    other = auth.current_identity(other_id)
    gate = Barrier(2)

    def deactivate(actor):
        gate.wait(timeout=5)
        try:
            service.update(actor, actor.id, {"is_active": False})
            return "OK"
        except OperationProblem as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(deactivate, (admin, other))) == ["LAST_ACTIVE_ADMIN", "OK"]


@pytest.mark.parametrize("password,confirmation", [
    ("short", "short"), ("long-enough-password", "not-matching-password"), ("😀" * 19, "😀" * 19),
])
def test_password_bounds(password, confirmation):
    with pytest.raises(OperationProblem, match="72 UTF-8 bytes"):
        hash_password(password, confirmation)


def test_bcrypt_exactly_72_bytes():
    value = "😀" * 18
    assert bcrypt.checkpw(value.encode(), hash_password(value, value).encode())


def test_migrate_0004_data_and_old_column_compatibility(tmp_path, demo_hash, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "old.db").as_posix())
    get_settings.cache_clear()
    settings = Settings(_env_file=None)
    config = Config(str(ROOT / "alembic.ini"))
    engine = build_engine(settings)
    now = datetime(2026, 1, 1)
    try:
        command.upgrade(config, "0004_attendance_settings")
        old = sa.MetaData()
        old.reflect(engine)
        users, rooms, notices = (old.tables[key] for key in ("users", "rooms", "notices"))
        with engine.begin() as conn:
            conn.execute(rooms.insert().values(id=1, created_at=now, hostel_code="DEMO-HOSTEL", room_number="G1",
                                              room_type="attached", capacity=1))
            conn.execute(users.insert().values(id=1, created_at=now, role="warden", staff_id="LEGACY-WARDEN",
                                              hostel_code="DEMO-HOSTEL", password_hash=demo_hash))
            conn.execute(users.insert().values(id=2, created_at=now, role="student", usn="LEGACY-STUDENT",
                                              hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT", room_id=1,
                                              confirmed_room_type="attached", room_type_confirmed_by=1,
                                              room_type_confirmed_at=now, password_hash=demo_hash))
            conn.execute(notices.insert().values(id=1, created_at=now, author_id=1, hostel_code="DEMO-HOSTEL",
                                                title="Legacy notice", body="Synthetic content",
                                                language="en", ai_assisted=False))
            before = [conn.execute(sa.select(table).order_by(table.c.id)).all() for table in (users, rooms, notices)]
        command.upgrade(config, SCHEMA_REVISION)
        with engine.begin() as conn:
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []
            assert [conn.execute(sa.select(table).order_by(table.c.id)).all() for table in (users, rooms, notices)] == before
            assert conn.execute(sa.select(UserAccount.email, UserAccount.session_version)).all() == [(None, 0), (None, 0)]
            conn.execute(users.insert().values(id=3, created_at=now, role="principal", staff_id="AFTER-UPGRADE",
                                              password_hash=demo_hash))
            assert conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == SCHEMA_REVISION
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_postgresql_account_management_sql(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://compile@localhost/offline")
    get_settings.cache_clear()
    output = StringIO()
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini"), output_buffer=output),
                        f"0004_attendance_settings:{SCHEMA_REVISION}", sql=True)
    finally:
        get_settings.cache_clear()
    sql = " ".join(output.getvalue().lower().split())
    assert "alter table users add column email varchar(254)" in sql
    assert "add constraint uq_users_email unique (email)" in sql
    assert "create table account_audits" in sql
    assert "admin" in sql
