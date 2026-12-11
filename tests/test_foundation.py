"""Database contracts against a migrated, disposable SQLite database."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from app.models import Base, Complaint, FeeLedger, HostelActivity, Notice, Room, UserAccount
from app.seed_demo import seed_demo

HOSTEL = "DEMO-HOSTEL"
TIME = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)


def student(password_hash, **overrides):
    fields = dict(role="student", usn="TEST-USN", hostel_code=HOSTEL,
                  department_code="DEMO-DEPT", password_hash=password_hash)
    fields.update(overrides)
    return UserAccount(**fields)


@pytest.fixture
def records(sqlite_foundation, demo_hash):
    _, _, factory = sqlite_foundation
    with factory.begin() as session:
        account = student(demo_hash)
        warden = UserAccount(role="warden", staff_id="TEST-STAFF", hostel_code=HOSTEL,
                             password_hash=demo_hash)
        room = Room(hostel_code=HOSTEL, room_number="1", room_type="attached", capacity=1)
        session.add_all([account, warden, room])
        session.flush()
        return account.id, warden.id, room.id


def test_schema_inventory_and_foreign_keys(sqlite_foundation):
    _, engine, _ = sqlite_foundation
    assert set(inspect(engine).get_table_names()) == set(Base.metadata.tables) | {"alembic_version"}
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1


def test_nullable_room_and_student_allocation(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id, warden_id, room_id = records
    with factory.begin() as session:
        account = session.get(UserAccount, student_id)
        assert account.room_id is None
        assert session.get(UserAccount, warden_id).room_id is None
        account.confirmed_room_type = "attached"
        account.room_type_confirmed_by = warden_id
        account.room_type_confirmed_at = TIME
        account.room_id = room_id


@pytest.mark.parametrize("scenario", ["staff_room", "missing_room", "unknown_role", "wrong_scope",
                                     "duplicate_usn", "duplicate_staff_id", "partial_confirmation"])
def test_invalid_user_rows(sqlite_foundation, records, demo_hash, scenario):
    _, _, factory = sqlite_foundation
    _, warden_id, room_id = records
    candidates = {
        "staff_room": UserAccount(role="principal", staff_id="TEST-PRINCIPAL",
                                  password_hash=demo_hash, room_id=room_id),
        "missing_room": student(demo_hash, usn="ANOTHER", room_id=9999,
                                confirmed_room_type="attached", room_type_confirmed_by=warden_id,
                                room_type_confirmed_at=TIME),
        "unknown_role": student(demo_hash, usn="ANOTHER", role="operator"),
        "wrong_scope": student(demo_hash, usn="ANOTHER", department_code=None),
        "duplicate_usn": student(demo_hash),
        "duplicate_staff_id": UserAccount(role="principal", staff_id="TEST-STAFF",
                                          password_hash=demo_hash),
        "partial_confirmation": student(demo_hash, usn="ANOTHER", confirmed_room_type="attached"),
    }
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(candidates[scenario])


@pytest.mark.parametrize("field", ["hostel_code", "department_code"])
def test_reject_unknown_scope(sqlite_foundation, demo_hash, field):
    _, _, factory = sqlite_foundation
    with pytest.raises(ValueError, match=field), factory.begin() as session:
        session.add(student(demo_hash, **{field: "UNKNOWN"}))


def test_reject_plaintext_password(sqlite_foundation):
    _, _, factory = sqlite_foundation
    with pytest.raises(StatementError, match="bcrypt"), factory.begin() as session:
        session.add(student("plaintext-demo-input"))


@pytest.mark.parametrize("number,room_type,capacity", [
    ("2", "suite", 1), ("2", "attached", 0), ("2", "attached", -1),
    ("1", "attached", 1), ("2", "attached", 1.5),
])
def test_invalid_room_rows(sqlite_foundation, records, number, room_type, capacity):
    _, _, factory = sqlite_foundation
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(Room(hostel_code=HOSTEL, room_number=number, room_type=room_type,
                         capacity=capacity))


def test_utc_roundtrip(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    _, _, room_id = records
    offset = timezone(timedelta(hours=5, minutes=30))
    with factory.begin() as session:
        session.get(Room, room_id).created_at = TIME.astimezone(offset)
    with factory() as session:
        found = session.get(Room, room_id).created_at
        assert found == TIME and found.tzinfo == timezone.utc


def complaint_values(student_id):
    return dict(student_id=student_id, hostel_code=HOSTEL, title="Synthetic issue",
                description="Synthetic description", category="other", priority="low",
                ai_assisted=False)


@pytest.mark.parametrize("overrides", [
    {"ai_assisted": True}, {"category": "unapproved"}, {"reopen_requested": True},
    {"status": "reopened"}, {"reopen_decision": "rejected"},
])
def test_invalid_complaint_shapes(sqlite_foundation, records, overrides):
    _, _, factory = sqlite_foundation
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(Complaint(**(complaint_values(records[0]) | overrides)))


def test_reopening_snapshot_and_audit(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id, warden_id, _ = records
    with factory.begin() as session:
        complaint = Complaint(**complaint_values(student_id), status="resolved",
                              resolved_by_id=warden_id, resolved_at=TIME,
                              reopen_requested=True, reopen_reason="Synthetic reason",
                              reopen_requested_at=TIME)
        session.add(complaint)
        session.flush()
        session.add(HostelActivity(kind="complaint_reopen", hostel_code=HOSTEL,
                                   actor_id=student_id, complaint_id=complaint.id,
                                   reopen_action="requested", reopen_event_reason="Synthetic reason"))
        complaint.reopen_requested = False
        complaint.reopen_decision = "approved"
        complaint.reopen_decided_by = warden_id
        complaint.reopen_decided_at = TIME
        complaint.status = "reopened"
        complaint.resolved_by_id = complaint.resolved_at = None


def test_attendance_unique_across_methods(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id, warden_id, _ = records
    with factory.begin() as session:
        attendance_session = HostelActivity(
            kind="session", hostel_code=HOSTEL, actor_id=warden_id, opened_at=TIME,
            closes_at=TIME + timedelta(minutes=15), qr_expiry_seconds=60, geofence_radius_m=100,
        )
        session.add(attendance_session)
        session.flush()
        session_id = attendance_session.id
    payload = dict(kind="attendance", hostel_code=HOSTEL, student_id=student_id,
                   session_id=session_id, recorded_at=TIME)
    with factory.begin() as session:
        session.add(HostelActivity(**payload, method="qr_gps", actor_id=student_id))
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(HostelActivity(**payload, method="password", actor_id=warden_id))


def test_reject_unrelated_activity_fields(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id, warden_id, _ = records
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(HostelActivity(
            kind="session", hostel_code=HOSTEL, actor_id=warden_id, student_id=student_id,
            opened_at=TIME, closes_at=TIME + timedelta(minutes=1),
            qr_expiry_seconds=60, geofence_radius_m=100,
        ))


def test_visit_correction_keeps_source_and_is_unique(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id, warden_id, _ = records
    with factory.begin() as session:
        visit = HostelActivity(kind="visit", hostel_code=HOSTEL, actor_id=warden_id,
                               student_id=student_id, visitor_name="Synthetic Visitor",
                               visitor_contact="+910000000000", visit_purpose="Test", entry_at=TIME)
        session.add(visit)
        session.flush()
        visit_id = visit.id
    values = dict(kind="visit_checkout_correction", hostel_code=HOSTEL, actor_id=warden_id,
                  visit_id=visit_id, exit_at=TIME, corrected_by=warden_id,
                  corrected_at=TIME, correction_reason="Synthetic correction")
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(HostelActivity(**(values | {"correction_reason": None})))
    with factory.begin() as session:
        session.add(HostelActivity(**values))
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(HostelActivity(**values))
    with factory() as session:
        assert session.get(HostelActivity, visit_id).exit_at is None


@pytest.mark.parametrize("room_type,amount", [("attached", 8000000), ("non_attached", 7000000)])
def test_unallocated_assessment_and_duplicate(sqlite_foundation, records, room_type, amount):
    _, _, factory = sqlite_foundation
    student_id, warden_id, _ = records
    values = dict(entry_kind="assessment", student_id=student_id, hostel_code=HOSTEL,
                  academic_year_start=2026, assessed_room_type=room_type, amount_paise=amount)
    with factory.begin() as session:
        account = session.get(UserAccount, student_id)
        account.preferred_room_type = room_type
        account.confirmed_room_type = room_type
        account.room_type_confirmed_by = warden_id
        account.room_type_confirmed_at = TIME
        assert account.room_id is None
        session.add(FeeLedger(**values))
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(FeeLedger(**values))
    with factory.begin() as session:
        account = session.get(UserAccount, student_id)
        account.confirmed_room_type = "non_attached" if room_type == "attached" else "attached"
    with factory() as session:
        assessment = session.scalar(select(FeeLedger))
        assert assessment.assessed_room_type == room_type
        assert assessment.amount_paise == amount


@pytest.mark.parametrize("amount", [-1, 0, 8000001, 8000000.5])
def test_invalid_assessment_amount(sqlite_foundation, records, amount):
    _, _, factory = sqlite_foundation
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(FeeLedger(entry_kind="assessment", student_id=records[0],
                              hostel_code=HOSTEL, academic_year_start=2026,
                              assessed_room_type="attached", amount_paise=amount))


def test_positive_payment_and_unique_simulation_reference(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    student_id = records[0]
    with factory.begin() as session:
        assessment = FeeLedger(entry_kind="assessment", student_id=student_id,
                               hostel_code=HOSTEL, academic_year_start=2026,
                               assessed_room_type="attached", amount_paise=8000000)
        session.add(assessment)
        session.flush()
        assessment_id = assessment.id
    values = dict(entry_kind="payment", student_id=student_id, hostel_code=HOSTEL,
                  assessment_id=assessment_id, simulation_ref="synthetic-ref")
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(FeeLedger(**values, amount_paise=0))
    with factory.begin() as session:
        session.add(FeeLedger(**values, amount_paise=1))
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(FeeLedger(**values, amount_paise=1))


def test_approved_notice_persists_and_unapproved_fails(sqlite_foundation, records):
    _, _, factory = sqlite_foundation
    warden_id = records[1]
    values = dict(hostel_code=HOSTEL, author_id=warden_id, title="Test", body="Synthetic notice",
                  language="kn", ai_assisted=True, published_at=TIME)
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(Notice(**values))
    with factory.begin() as session:
        session.add(Notice(**values, approved_by_id=warden_id, approved_at=TIME))
    with factory() as session:
        assert session.scalar(select(Notice)).published_at == TIME


def test_repeat_synthetic_seed(sqlite_foundation):
    settings, _, factory = sqlite_foundation
    enabled = settings.model_copy(update={"enable_demo_seed": True})
    assert seed_demo(enabled, "synthetic-demo-password") == 4
    with factory() as session:
        before = dict(session.execute(select(UserAccount.id, UserAccount.password_hash)).all())
    assert seed_demo(enabled, "different-demo-password") == 0
    with factory() as session:
        assert dict(session.execute(select(UserAccount.id, UserAccount.password_hash)).all()) == before
        assert session.scalar(select(UserAccount).where(UserAccount.role == "student")).room_id is None
