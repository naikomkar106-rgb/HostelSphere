"""UAT corrections tested against disposable SQLite and offline migration SQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, select

from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory
from app.models import FeeLedger, UserAccount
from app.repositories.scope_transition import apply_scope_map, inventory, tables
from app.services.academic_year import AcademicYearService
from app.services.ai_privacy import NOTICE_TOPICS, safe_concepts
from app.services.attendance import AttendanceService
from app.services.authentication import Identity
from app.services.hostel_operations import OperationProblem
from app.services.notices import NoticeService
from app.services.payments import PaymentService, receipt_pdf

KEY = b"isolated-final-operations-key-longer-than-thirty-two-bytes"
ORIGIN = "https://checkout.example.test"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def scenario(sqlite_foundation, demo_hash):
    _, _, factory = sqlite_foundation
    with factory.begin() as db:
        records = [UserAccount(role="student", usn="P-01", hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT",
                               full_name="Example Resident", password_hash=demo_hash),
                   UserAccount(role="student", usn="P-02", hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT",
                               password_hash=demo_hash),
                   UserAccount(role="warden", staff_id="W-01", hostel_code="DEMO-HOSTEL", password_hash=demo_hash),
                   UserAccount(role="hod", staff_id="H-01", department_code="DEMO-DEPT", password_hash=demo_hash),
                   UserAccount(role="admin", staff_id="A-01", password_hash=demo_hash)]
        db.add_all(records)
        db.flush()
        people = [Identity(row.id, row.role, row.hostel_code, row.department_code) for row in records]
        fee = FeeLedger(entry_kind="assessment", student_id=people[0].id, hostel_code="DEMO-HOSTEL",
                        amount_paise=8_000_000, academic_year_start=2026, assessed_room_type="attached")
        db.add(fee)
        db.flush()
        fee_id = fee.id
    clock = [datetime(2026, 12, 12, 9, tzinfo=timezone.utc)]
    return factory, people, fee_id, clock


def payments(scenario):
    factory, _, _, clock = scenario
    return PaymentService(factory, KEY, ORIGIN, clock=lambda: clock[0])


@pytest.mark.parametrize("method", ["qr", "demo_upi"])
def test_payment_order_is_durable_owned_idempotent_and_receipted(scenario, method):
    factory, (student, other, warden, hod, _), assessment, clock = scenario
    first = payments(scenario)
    order = first.create_order(student, assessment, 2_000_000, method, ORIGIN)
    reference = order["reference"]
    assert len(reference) == 32 and order["checkout_path"].endswith(reference)
    assert ("qr_image" in order) == (method == "qr")
    assert order["balance_paise"] == 8_000_000
    with pytest.raises(OperationProblem):
        first.status(other, reference)
    settings = get_settings()
    fresh_engine = build_engine(settings)
    try:
        fresh_instance = PaymentService(build_session_factory(fresh_engine, settings), KEY, ORIGIN, clock=lambda: clock[0])
        assert fresh_instance.status(student, reference)["status"] == "pending"
        paid = fresh_instance.authorize(student, reference, "authorize")
    finally:
        fresh_engine.dispose()
    assert paid["status"] == "successful" and paid["balance_paise"] == 6_000_000
    assert first.authorize(student, reference, "authorize")["payment_id"] == paid["payment_id"]
    with factory() as db:
        assert len(db.scalars(select(FeeLedger).where(FeeLedger.entry_kind == "payment")).all()) == 1
    receipt = first.receipt(warden, paid["payment_id"])
    assert receipt["time"] == "02:30 PM" and receipt["balance"] == 6_000_000
    assert receipt_pdf(receipt).startswith(b"%PDF-1.4")
    for actor in (other, hod):
        with pytest.raises(OperationProblem):
            first.receipt(actor, paid["payment_id"])


@pytest.mark.parametrize("action,expected", [("simulate_decline", "failed"), ("cancel", "cancelled"), ("expire", "expired")])
def test_non_successful_orders_do_not_change_fees(scenario, action, expected):
    _, (student, *_), assessment, clock = scenario
    service = payments(scenario)
    order = service.create_order(student, assessment, 8_000_000, "demo_upi", ORIGIN)
    if action == "expire":
        clock[0] = order["expires_at"]
        assert service.status(student, order["reference"])["status"] == "expired"
    result = service.authorize(student, order["reference"], action)
    assert result["status"] == expected and result["balance_paise"] == 8_000_000
    assert service.authorize(student, order["reference"], "authorize")["status"] == expected


@pytest.mark.parametrize("amount", [0, -100, 8_000_001, 1.25])
def test_invalid_amounts(scenario, amount):
    _, (student, *_), assessment, _ = scenario
    with pytest.raises(OperationProblem):
        payments(scenario).create_order(student, assessment, amount, "qr", ORIGIN)


def test_same_assessment_concurrent_completion(scenario):
    factory, (student, *_), assessment, _ = scenario
    service = payments(scenario)
    refs = [service.create_order(student, assessment, 5_000_000, "demo_upi", ORIGIN)["reference"] for _ in range(2)]
    gate = Barrier(2, timeout=8)

    def settle(ref):
        gate.wait()
        return service.authorize(student, ref, "authorize")["status"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(settle, refs)) == ["failed", "successful"]
    with factory() as db:
        payment = db.scalars(select(FeeLedger).where(FeeLedger.entry_kind == "payment")).one()
        assert payment.amount_paise == 5_000_000


def test_warden_alone_can_change_year_without_touching_ledger(scenario):
    factory, (student, other, warden, hod, admin), assessment, _ = scenario
    academic = AcademicYearService(factory, KEY, {"DEMO-HOSTEL"})
    with factory() as db:
        old = db.get(FeeLedger, assessment).academic_year_start
    assert academic.change(warden, old + 1) == {"DEMO-HOSTEL": old + 1}
    assert academic.read(student) == {"DEMO-HOSTEL": old + 1}
    for actor in (student, hod, admin, Identity(admin.id, "warden", "DEMO-HOSTEL", None, admin_scope=True)):
        with pytest.raises(OperationProblem) as denied:
            academic.change(actor, old + 2)
        assert denied.value.code == "WARDEN_REQUIRED"
    with factory() as db:
        assert db.get(FeeLedger, assessment).academic_year_start == old


def test_scheduled_attendance_boundaries_and_daily_status(scenario):
    factory, (student, other, warden, hod, _), _, clock = scenario
    service = AttendanceService(factory, KEY, clock=lambda: clock[0])
    start, end = clock[0] + timedelta(minutes=5), clock[0] + timedelta(minutes=15)
    for first, last in ((end, start), (end, end), (start, datetime.max.replace(tzinfo=timezone.utc))):
        with pytest.raises(OperationProblem) as invalid:
            service.start(warden, 15, 100, 0, 0, first, last)
        assert invalid.value.code == "INVALID_SCHEDULE"
    slot = service.start(warden, 15, 100, 0, 0, start, end)
    with pytest.raises(OperationProblem) as overlap:
        service.start(warden, 15, 100, 0, 0, start, end)
    assert overlap.value.code == "SCHEDULE_OVERLAP"
    with pytest.raises(OperationProblem) as early:
        service.issue(warden, slot["id"], "qr")
    assert early.value.code == "SESSION_NOT_STARTED"
    assert service.daily(hod)["pending"] == 2
    assert service.daily(hod)["available_dates"] == [start.date()]
    clock[0] = start
    token = service.issue(warden, slot["id"], "qr")["qr_token"]
    service.check_qr(student, slot["id"], token, 0, 0)
    assert service.daily(hod)["present"] == 1
    assert service.daily(other)["pending"] == 1
    assert service.daily(hod, start.date() - timedelta(days=1))["unrecorded"] == 2
    clock[0] = end
    assert service.daily(hod)["absent"] == 1
    assert service.daily(Identity(hod.id, "hod", None, "OTHER"))["total"] == 0
    with pytest.raises(OperationProblem) as closed:
        service.issue(warden, slot["id"], "qr")
    assert closed.value.code == "SESSION_CLOSED"


@pytest.mark.parametrize("title", ["Water supply interruptions", "Room inspections", "Fee reminders", "Roll call instructions",
                                  "Hostel rules", "Holiday announcements", "Mess announcements", "Safety announcements",
                                  "General meetings", "Cleanliness instructions", "Hostel maintenance",
                                  "Electricity interruptions"])
def test_notice_vocabulary_is_projected(title):
    concepts = safe_concepts(title + " for private person account details", NOTICE_TOPICS)
    assert concepts and "private" not in " ".join(concepts)


def test_notice_audience_and_manual_approval(scenario):
    factory, (student, other, warden, hod, _), _, _ = scenario
    notices = NoticeService(factory, KEY)
    draft = notices.create(warden, "School break", "Synthetic manual draft.", "en", None, department_code="DEMO-DEPT")
    assert notices.list(student, None, 25, None)["data"] == []
    notices.publish(warden, draft["id"], True, draft["reviewed_digest"])
    assert notices.read(student, draft["id"])["title"] == "School break"
    with pytest.raises(OperationProblem):
        notices.read(Identity(student.id, "student", "DEMO-HOSTEL", "OTHER"), draft["id"])


def test_scope_mapping_is_explicit_and_preserves_credential_links(scenario):
    factory, _, _, _ = scenario
    engine = factory.kw["bind"]
    with engine.begin() as conn:
        needed = inventory(conn, tables())
    for key, value in needed.items():
        value["to"] = "ANUJ-BOYS" if key.endswith("hostel_code") else "CSE"
    with pytest.raises(ValueError, match="exactly"):
        with engine.begin() as conn:
            apply_scope_map(conn, {})
    with engine.begin() as conn:
        assert apply_scope_map(conn, needed) == len(needed)
    with engine.connect() as conn:
        assert not inventory(conn, tables())
        assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []


def test_postgres_additive_operational_schema_compiles(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://compile@localhost/offline")
    get_settings.cache_clear()
    output = StringIO()
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini"), output_buffer=output),
                        "0005_account_management:0006_hostel_operations", sql=True)
    finally:
        get_settings.cache_clear()
    ddl = output.getvalue()
    assert "CREATE TABLE payment_orders" in ddl and "CREATE TABLE hostel_settings" in ddl
    assert "DROP TABLE" not in ddl and "ALTER TABLE users" not in ddl


def test_upgrade_existing_revision_preserves_five_accounts_and_finance(tmp_path, monkeypatch, demo_hash):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "pre-uat.db").as_posix())
    get_settings.cache_clear()
    config = Config(str(ROOT / "alembic.ini"))
    engine = build_engine(Settings(_env_file=None))
    now = datetime(2026, 1, 1)
    try:
        command.upgrade(config, "0005_account_management")
        old = MetaData()
        users = Table("users", old, autoload_with=engine)
        fee = Table("fee_ledger", old, autoload_with=engine)
        with engine.begin() as conn:
            rows = (("student", "DEMO-HOSTEL", "DEMO-DEPT"), ("warden", "DEMO-HOSTEL", None),
                    ("hod", None, "DEMO-DEPT"), ("principal", None, None), ("admin", None, None))
            for seq, (role, hostel, dept) in enumerate(rows, start=1):
                conn.execute(users.insert().values(id=seq, role=role, hostel_code=hostel, department_code=dept,
                    password_hash=demo_hash, created_at=now, usn="OLD-STUDENT" if role == "student" else None,
                    staff_id=None if role == "student" else "OLD-" + role.upper()))
            conn.execute(fee.insert().values(id=1, entry_kind="assessment", amount_paise=8_000_000,
                         student_id=1, hostel_code="DEMO-HOSTEL", academic_year_start=2026,
                         assessed_room_type="attached", created_at=now))
            conn.execute(fee.insert().values(id=2, entry_kind="payment", amount_paise=2_000_000, student_id=1,
                         hostel_code="DEMO-HOSTEL", assessment_id=1, simulation_ref="historic-demo", created_at=now))
            before = (conn.execute(select(users).order_by(users.c.id)).all(),
                      conn.execute(select(fee).order_by(fee.c.id)).all())
        command.upgrade(config, "0006_hostel_operations")
        with engine.connect() as conn:
            assert before == (conn.execute(select(users).order_by(users.c.id)).all(),
                              conn.execute(select(fee).order_by(fee.c.id)).all())
            assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_public_scope_defaults_are_canonical():
    settings = Settings(_env_file=None, hostel_codes=None, department_codes=None)
    assert settings.hostels == {"SHARADA-GIRLS", "ANUJ-BOYS"}
    assert settings.departments == {"CSE", "CS-AI", "CHEMICAL", "MECHANICAL", "CIVIL", "EC", "EE", "BIOMEDICAL"}
