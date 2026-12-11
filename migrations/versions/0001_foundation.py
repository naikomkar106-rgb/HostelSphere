"""Create the six HostelSphere application tables."""

from alembic import op
import sqlalchemy as sa

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("room_number", sa.String(32), nullable=False),
        sa.Column("room_type", sa.String(12), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_rooms"),
        sa.UniqueConstraint("hostel_code", "room_number", name="uq_rooms_hostel_code_room_number"),
        sa.CheckConstraint(
            "room_type IN ('attached', 'non_attached')",
            name="ck_rooms_room_type",
        ),
        sa.CheckConstraint(
            "capacity > 0 AND capacity = CAST(capacity AS INTEGER)",
            name="ck_rooms_capacity",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_rooms_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(room_number)) > 0 AND length(room_number) <= 32",
            name="ck_rooms_text_room_number",
        ),
        sa.CheckConstraint(
            "length(trim(room_type)) > 0 AND length(room_type) <= 12",
            name="ck_rooms_text_room_type",
        ),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
        sa.Column("usn", sa.String(32), nullable=True),
        sa.Column("staff_id", sa.String(32), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("department_code", sa.String(32), nullable=True),
        sa.Column("hostel_code", sa.String(32), nullable=True),
        sa.Column("room_id", sa.Integer(), nullable=True),
        sa.Column("preferred_room_type", sa.String(12), nullable=True),
        sa.Column("confirmed_room_type", sa.String(12), nullable=True),
        sa.Column("room_type_confirmed_by", sa.Integer(), nullable=True),
        sa.Column("room_type_confirmed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], name="fk_users_room_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_type_confirmed_by"], ["users.id"], name="fk_users_room_type_confirmed_by", ondelete="RESTRICT"),
        sa.UniqueConstraint("usn", name="uq_users_usn"),
        sa.UniqueConstraint("staff_id", name="uq_users_staff_id"),
        sa.CheckConstraint(
            "role IN ('student', 'warden', 'principal', 'hod')",
            name="ck_users_role",
        ),
        sa.CheckConstraint(
            (
                "(role = 'student' AND usn IS NOT NULL AND staff_id IS NULL) OR (role <> 'student' AND usn IS NULL "
                "AND staff_id IS NOT NULL)"
            ),
            name="ck_users_identifier",
        ),
        sa.CheckConstraint(
            (
                "(role = 'student' AND hostel_code IS NOT NULL AND department_code IS NOT NULL) OR (role = 'warden' "
                "AND hostel_code IS NOT NULL AND department_code IS NULL) OR (role = 'hod' AND hostel_code IS NULL "
                "AND department_code IS NOT NULL) OR (role = 'principal' AND hostel_code IS NULL AND "
                "department_code IS NULL)"
            ),
            name="ck_users_scope",
        ),
        sa.CheckConstraint(
            (
                "role = 'student' OR (room_id IS NULL AND preferred_room_type IS NULL AND confirmed_room_type IS "
                "NULL)"
            ),
            name="ck_users_room_fields",
        ),
        sa.CheckConstraint(
            "room_id IS NULL OR confirmed_room_type IS NOT NULL",
            name="ck_users_allocated_type",
        ),
        sa.CheckConstraint(
            "preferred_room_type IN ('attached', 'non_attached')",
            name="ck_users_preferred_type",
        ),
        sa.CheckConstraint(
            "confirmed_room_type IN ('attached', 'non_attached')",
            name="ck_users_confirmed_type",
        ),
        sa.CheckConstraint(
            (
                "(confirmed_room_type IS NULL AND room_type_confirmed_by IS NULL AND room_type_confirmed_at IS "
                "NULL) OR (confirmed_room_type IS NOT NULL AND room_type_confirmed_by IS NOT NULL AND "
                "room_type_confirmed_at IS NOT NULL)"
            ),
            name="ck_users_confirmation",
        ),
        sa.CheckConstraint(
            "length(password_hash) = 60 AND substr(password_hash, 1, 4) IN ('$2a$', '$2b$', '$2y$')",
            name="ck_users_bcrypt_shape",
        ),
        sa.CheckConstraint(
            "length(trim(role)) > 0 AND length(role) <= 12",
            name="ck_users_text_role",
        ),
        sa.CheckConstraint(
            "length(trim(usn)) > 0 AND length(usn) <= 32",
            name="ck_users_text_usn",
        ),
        sa.CheckConstraint(
            "length(trim(staff_id)) > 0 AND length(staff_id) <= 32",
            name="ck_users_text_staff_id",
        ),
        sa.CheckConstraint(
            "length(trim(department_code)) > 0 AND length(department_code) <= 32",
            name="ck_users_text_department_code",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_users_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(preferred_room_type)) > 0 AND length(preferred_room_type) <= 12",
            name="ck_users_text_preferred_room_type",
        ),
        sa.CheckConstraint(
            "length(trim(confirmed_room_type)) > 0 AND length(confirmed_room_type) <= 12",
            name="ck_users_text_confirmed_room_type",
        ),
    )
    op.create_index("ix_users_room_id", "users", ["room_id"])
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("priority", sa.String(8), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default='submitted'),
        sa.Column("ai_assisted", sa.Boolean(), nullable=False),
        sa.Column("student_approved_at", sa.DateTime(), nullable=True),
        sa.Column("suggested_solution", sa.Text(), nullable=True),
        sa.Column("solution_reviewed_by_id", sa.Integer(), nullable=True),
        sa.Column("solution_reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("resolved_by_id", sa.Integer(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("reopen_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reopen_reason", sa.Text(), nullable=True),
        sa.Column("reopen_requested_at", sa.DateTime(), nullable=True),
        sa.Column("reopen_decision", sa.String(8), nullable=True),
        sa.Column("reopen_decided_by", sa.Integer(), nullable=True),
        sa.Column("reopen_decided_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_complaints"),
        sa.CheckConstraint("ai_assisted IN (true, false)", name="ck_complaints_ai_boolean"),
        sa.CheckConstraint("reopen_requested IN (true, false)", name="ck_complaints_reopen_boolean"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name="fk_complaints_student_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["solution_reviewed_by_id"], ["users.id"], name="fk_complaints_solution_reviewed_by_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["users.id"], name="fk_complaints_resolved_by_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reopen_decided_by"], ["users.id"], name="fk_complaints_reopen_decided_by", ondelete="RESTRICT"),
        sa.CheckConstraint(
            "category IN ('electrical', 'plumbing', 'cleanliness', 'internet', 'furniture', 'safety', 'other')",
            name="ck_complaints_category",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_complaints_priority",
        ),
        sa.CheckConstraint(
            "status IN ('submitted', 'acknowledged', 'in_progress', 'resolved', 'reopened')",
            name="ck_complaints_status",
        ),
        sa.CheckConstraint(
            (
                "(ai_assisted AND student_approved_at IS NOT NULL) OR (NOT ai_assisted AND student_approved_at IS "
                "NULL)"
            ),
            name="ck_complaints_student_approval",
        ),
        sa.CheckConstraint(
            (
                "(solution_reviewed_by_id IS NULL AND solution_reviewed_at IS NULL) OR (solution_reviewed_by_id IS "
                "NOT NULL AND solution_reviewed_at IS NOT NULL AND suggested_solution IS NOT NULL)"
            ),
            name="ck_complaints_solution_review",
        ),
        sa.CheckConstraint(
            (
                "(status = 'resolved' AND resolved_by_id IS NOT NULL AND resolved_at IS NOT NULL) OR (status <> "
                "'resolved' AND resolved_by_id IS NULL AND resolved_at IS NULL)"
            ),
            name="ck_complaints_resolution",
        ),
        sa.CheckConstraint(
            "reopen_decision IN ('approved', 'rejected')",
            name="ck_complaints_reopen_decision",
        ),
        sa.CheckConstraint(
            (
                "(NOT reopen_requested AND reopen_reason IS NULL AND reopen_requested_at IS NULL AND "
                "reopen_decision IS NULL AND reopen_decided_by IS NULL AND reopen_decided_at IS NULL) OR "
                "(reopen_requested AND status = 'resolved' AND reopen_reason IS NOT NULL AND reopen_requested_at IS "
                "NOT NULL AND reopen_decision IS NULL AND reopen_decided_by IS NULL AND reopen_decided_at IS NULL) "
                "OR (NOT reopen_requested AND reopen_reason IS NOT NULL AND reopen_requested_at IS NOT NULL AND "
                "reopen_decision IS NOT NULL AND reopen_decided_by IS NOT NULL AND reopen_decided_at IS NOT NULL "
                "AND reopen_decided_at >= reopen_requested_at)"
            ),
            name="ck_complaints_reopen_shape",
        ),
        sa.CheckConstraint(
            "status <> 'reopened' OR (reopen_decision IS NOT NULL AND reopen_decision = 'approved')",
            name="ck_complaints_reopened_requires_approval",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_complaints_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200",
            name="ck_complaints_text_title",
        ),
        sa.CheckConstraint(
            "length(trim(description)) > 0",
            name="ck_complaints_text_description",
        ),
        sa.CheckConstraint(
            "length(trim(category)) > 0 AND length(category) <= 16",
            name="ck_complaints_text_category",
        ),
        sa.CheckConstraint(
            "length(trim(priority)) > 0 AND length(priority) <= 8",
            name="ck_complaints_text_priority",
        ),
        sa.CheckConstraint(
            "length(trim(status)) > 0 AND length(status) <= 16",
            name="ck_complaints_text_status",
        ),
        sa.CheckConstraint(
            "length(trim(suggested_solution)) > 0",
            name="ck_complaints_text_suggested_solution",
        ),
        sa.CheckConstraint(
            "length(trim(reopen_reason)) > 0",
            name="ck_complaints_text_reopen_reason",
        ),
        sa.CheckConstraint(
            "length(trim(reopen_decision)) > 0 AND length(reopen_decision) <= 8",
            name="ck_complaints_text_reopen_decision",
        ),
    )
    op.create_table(
        "hostel_activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("kind", sa.String(25), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=True),
        sa.Column("attendance_id", sa.Integer(), nullable=True),
        sa.Column("opened_at", sa.DateTime(), nullable=True),
        sa.Column("closes_at", sa.DateTime(), nullable=True),
        sa.Column("qr_expiry_seconds", sa.Integer(), nullable=True),
        sa.Column("geofence_radius_m", sa.Integer(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=True),
        sa.Column("method", sa.String(16), nullable=True),
        sa.Column("correction_effect", sa.String(12), nullable=True),
        sa.Column("correction_reason", sa.Text(), nullable=True),
        sa.Column("visit_id", sa.Integer(), nullable=True),
        sa.Column("corrected_by", sa.Integer(), nullable=True),
        sa.Column("corrected_at", sa.DateTime(), nullable=True),
        sa.Column("complaint_id", sa.Integer(), nullable=True),
        sa.Column("reopen_action", sa.String(12), nullable=True),
        sa.Column("reopen_event_reason", sa.Text(), nullable=True),
        sa.Column("visitor_name", sa.String(120), nullable=True),
        sa.Column("visitor_contact", sa.String(80), nullable=True),
        sa.Column("visit_purpose", sa.String(240), nullable=True),
        sa.Column("entry_at", sa.DateTime(), nullable=True),
        sa.Column("exit_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_hostel_activities"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name="fk_hostel_activities_student_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_hostel_activities_actor_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["session_id"], ["hostel_activities.id"], name="fk_hostel_activities_session_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["attendance_id"], ["hostel_activities.id"], name="fk_hostel_activities_attendance_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["visit_id"], ["hostel_activities.id"], name="fk_hostel_activities_visit_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["corrected_by"], ["users.id"], name="fk_hostel_activities_corrected_by", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name="fk_hostel_activities_complaint_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("session_id", "student_id", name="uq_hostel_activities_session_id_student_id"),
        sa.UniqueConstraint("visit_id", name="uq_hostel_activities_visit_id"),
        sa.CheckConstraint(
            (
                "kind IN ('session', 'attendance', 'correction', 'visit', 'visit_checkout_correction', "
                "'complaint_reopen')"
            ),
            name="ck_hostel_activities_kind",
        ),
        sa.CheckConstraint(
            (
                "kind <> 'session' OR (closes_at > opened_at AND qr_expiry_seconds > 0 AND qr_expiry_seconds = "
                "CAST(qr_expiry_seconds AS INTEGER) AND geofence_radius_m > 0 AND geofence_radius_m = "
                "CAST(geofence_radius_m AS INTEGER))"
            ),
            name="ck_hostel_activities_session_values",
        ),
        sa.CheckConstraint(
            "method IN ('qr_gps', 'password')",
            name="ck_hostel_activities_method",
        ),
        sa.CheckConstraint(
            "correction_effect IN ('void', 'reinstate')",
            name="ck_hostel_activities_correction_effect",
        ),
        sa.CheckConstraint(
            "reopen_action IN ('requested', 'approved', 'rejected')",
            name="ck_hostel_activities_reopen_action",
        ),
        sa.CheckConstraint(
            "kind <> 'visit' OR exit_at IS NULL OR exit_at >= entry_at",
            name="ck_hostel_activities_visit_time",
        ),
        sa.CheckConstraint(
            "kind <> 'visit_checkout_correction' OR (corrected_by = actor_id AND corrected_at >= exit_at)",
            name="ck_hostel_activities_checkout_correction",
        ),
        sa.CheckConstraint(
            (
                "(kind = 'session' AND student_id IS NULL AND session_id IS NULL AND attendance_id IS NULL AND "
                "opened_at IS NOT NULL AND closes_at IS NOT NULL AND qr_expiry_seconds IS NOT NULL AND "
                "geofence_radius_m IS NOT NULL AND recorded_at IS NULL AND method IS NULL AND correction_effect IS "
                "NULL AND correction_reason IS NULL AND visit_id IS NULL AND corrected_by IS NULL AND corrected_at "
                "IS NULL AND complaint_id IS NULL AND reopen_action IS NULL AND reopen_event_reason IS NULL AND "
                "visitor_name IS NULL AND visitor_contact IS NULL AND visit_purpose IS NULL AND entry_at IS NULL "
                "AND exit_at IS NULL) OR (kind = 'attendance' AND student_id IS NOT NULL AND session_id IS NOT NULL "
                "AND attendance_id IS NULL AND opened_at IS NULL AND closes_at IS NULL AND qr_expiry_seconds IS "
                "NULL AND geofence_radius_m IS NULL AND recorded_at IS NOT NULL AND method IS NOT NULL AND "
                "correction_effect IS NULL AND correction_reason IS NULL AND visit_id IS NULL AND corrected_by IS "
                "NULL AND corrected_at IS NULL AND complaint_id IS NULL AND reopen_action IS NULL AND "
                "reopen_event_reason IS NULL AND visitor_name IS NULL AND visitor_contact IS NULL AND visit_purpose "
                "IS NULL AND entry_at IS NULL AND exit_at IS NULL) OR (kind = 'correction' AND student_id IS NULL "
                "AND session_id IS NULL AND attendance_id IS NOT NULL AND opened_at IS NULL AND closes_at IS NULL "
                "AND qr_expiry_seconds IS NULL AND geofence_radius_m IS NULL AND recorded_at IS NULL AND method IS "
                "NULL AND correction_effect IS NOT NULL AND correction_reason IS NOT NULL AND visit_id IS NULL AND "
                "corrected_by IS NULL AND corrected_at IS NULL AND complaint_id IS NULL AND reopen_action IS NULL "
                "AND reopen_event_reason IS NULL AND visitor_name IS NULL AND visitor_contact IS NULL AND "
                "visit_purpose IS NULL AND entry_at IS NULL AND exit_at IS NULL) OR (kind = 'visit' AND student_id "
                "IS NOT NULL AND session_id IS NULL AND attendance_id IS NULL AND opened_at IS NULL AND closes_at "
                "IS NULL AND qr_expiry_seconds IS NULL AND geofence_radius_m IS NULL AND recorded_at IS NULL AND "
                "method IS NULL AND correction_effect IS NULL AND correction_reason IS NULL AND visit_id IS NULL "
                "AND corrected_by IS NULL AND corrected_at IS NULL AND complaint_id IS NULL AND reopen_action IS "
                "NULL AND reopen_event_reason IS NULL AND visitor_name IS NOT NULL AND visitor_contact IS NOT NULL "
                "AND visit_purpose IS NOT NULL AND entry_at IS NOT NULL) OR (kind = 'visit_checkout_correction' AND "
                "student_id IS NULL AND session_id IS NULL AND attendance_id IS NULL AND opened_at IS NULL AND "
                "closes_at IS NULL AND qr_expiry_seconds IS NULL AND geofence_radius_m IS NULL AND recorded_at IS "
                "NULL AND method IS NULL AND correction_effect IS NULL AND correction_reason IS NOT NULL AND "
                "visit_id IS NOT NULL AND corrected_by IS NOT NULL AND corrected_at IS NOT NULL AND complaint_id IS "
                "NULL AND reopen_action IS NULL AND reopen_event_reason IS NULL AND visitor_name IS NULL AND "
                "visitor_contact IS NULL AND visit_purpose IS NULL AND entry_at IS NULL AND exit_at IS NOT NULL) OR "
                "(kind = 'complaint_reopen' AND student_id IS NULL AND session_id IS NULL AND attendance_id IS NULL "
                "AND opened_at IS NULL AND closes_at IS NULL AND qr_expiry_seconds IS NULL AND geofence_radius_m IS "
                "NULL AND recorded_at IS NULL AND method IS NULL AND correction_effect IS NULL AND "
                "correction_reason IS NULL AND visit_id IS NULL AND corrected_by IS NULL AND corrected_at IS NULL "
                "AND complaint_id IS NOT NULL AND reopen_action IS NOT NULL AND reopen_event_reason IS NOT NULL AND "
                "visitor_name IS NULL AND visitor_contact IS NULL AND visit_purpose IS NULL AND entry_at IS NULL "
                "AND exit_at IS NULL)"
            ),
            name="ck_hostel_activities_shape",
        ),
        sa.CheckConstraint(
            "length(trim(kind)) > 0 AND length(kind) <= 25",
            name="ck_hostel_activities_text_kind",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_hostel_activities_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(method)) > 0 AND length(method) <= 16",
            name="ck_hostel_activities_text_method",
        ),
        sa.CheckConstraint(
            "length(trim(correction_effect)) > 0 AND length(correction_effect) <= 12",
            name="ck_hostel_activities_text_correction_effect",
        ),
        sa.CheckConstraint(
            "length(trim(correction_reason)) > 0",
            name="ck_hostel_activities_text_correction_reason",
        ),
        sa.CheckConstraint(
            "length(trim(reopen_action)) > 0 AND length(reopen_action) <= 12",
            name="ck_hostel_activities_text_reopen_action",
        ),
        sa.CheckConstraint(
            "length(trim(reopen_event_reason)) > 0",
            name="ck_hostel_activities_text_reopen_event_reason",
        ),
        sa.CheckConstraint(
            "length(trim(visitor_name)) > 0 AND length(visitor_name) <= 120",
            name="ck_hostel_activities_text_visitor_name",
        ),
        sa.CheckConstraint(
            "length(trim(visitor_contact)) > 0 AND length(visitor_contact) <= 80",
            name="ck_hostel_activities_text_visitor_contact",
        ),
        sa.CheckConstraint(
            "length(trim(visit_purpose)) > 0 AND length(visit_purpose) <= 240",
            name="ck_hostel_activities_text_visit_purpose",
        ),
    )
    op.create_index("ix_hostel_activities_attendance_id", "hostel_activities", ["attendance_id"])
    op.create_index("ix_hostel_activities_complaint_id", "hostel_activities", ["complaint_id"])
    op.create_table(
        "fee_ledger",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("entry_kind", sa.String(12), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=True),
        sa.Column("academic_year_start", sa.Integer(), nullable=True),
        sa.Column("assessed_room_type", sa.String(12), nullable=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("simulation_ref", sa.String(80), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_fee_ledger"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name="fk_fee_ledger_student_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assessment_id"], ["fee_ledger.id"], name="fk_fee_ledger_assessment_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("student_id", "academic_year_start", name="uq_fee_ledger_student_id_academic_year_start"),
        sa.UniqueConstraint("simulation_ref", name="uq_fee_ledger_simulation_ref"),
        sa.CheckConstraint(
            "amount_paise > 0 AND amount_paise = CAST(amount_paise AS BIGINT)",
            name="ck_fee_ledger_amount",
        ),
        sa.CheckConstraint(
            (
                "(entry_kind = 'assessment' AND assessment_id IS NULL AND academic_year_start IS NOT NULL AND "
                "academic_year_start >= 1 AND academic_year_start <= 9999 AND academic_year_start = "
                "CAST(academic_year_start AS INTEGER) AND assessed_room_type IS NOT NULL AND simulation_ref IS NULL "
                "AND ((assessed_room_type = 'attached' AND amount_paise = 8000000) OR (assessed_room_type = "
                "'non_attached' AND amount_paise = 7000000))) OR (entry_kind = 'payment' AND assessment_id IS NOT "
                "NULL AND academic_year_start IS NULL AND assessed_room_type IS NULL AND simulation_ref IS NOT "
                "NULL)"
            ),
            name="ck_fee_ledger_shape",
        ),
        sa.CheckConstraint(
            "length(trim(entry_kind)) > 0 AND length(entry_kind) <= 12",
            name="ck_fee_ledger_text_entry_kind",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_fee_ledger_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(assessed_room_type)) > 0 AND length(assessed_room_type) <= 12",
            name="ck_fee_ledger_text_assessed_room_type",
        ),
        sa.CheckConstraint(
            "length(trim(simulation_ref)) > 0 AND length(simulation_ref) <= 80",
            name="ck_fee_ledger_text_simulation_ref",
        ),
    )
    op.create_index("ix_fee_ledger_assessment_id", "fee_ledger", ["assessment_id"])
    op.create_table(
        "notices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("supersedes_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("ai_assisted", sa.Boolean(), nullable=False),
        sa.Column("approved_by_id", sa.Integer(), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_notices"),
        sa.CheckConstraint("ai_assisted IN (true, false)", name="ck_notices_ai_boolean"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name="fk_notices_author_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supersedes_id"], ["notices.id"], name="fk_notices_supersedes_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], name="fk_notices_approved_by_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("supersedes_id", name="uq_notices_supersedes_id"),
        sa.CheckConstraint(
            "language IN ('en', 'hi', 'mr', 'kn')",
            name="ck_notices_language",
        ),
        sa.CheckConstraint(
            (
                "(approved_by_id IS NULL AND approved_at IS NULL) OR (approved_by_id IS NOT NULL AND approved_at IS "
                "NOT NULL)"
            ),
            name="ck_notices_approval",
        ),
        sa.CheckConstraint(
            "published_at IS NULL OR (approved_at IS NOT NULL AND published_at >= approved_at)",
            name="ck_notices_publication",
        ),
        sa.CheckConstraint(
            "withdrawn_at IS NULL OR (published_at IS NOT NULL AND withdrawn_at >= published_at)",
            name="ck_notices_withdrawal",
        ),
        sa.CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_notices_text_hostel_code",
        ),
        sa.CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200",
            name="ck_notices_text_title",
        ),
        sa.CheckConstraint(
            "length(trim(body)) > 0",
            name="ck_notices_text_body",
        ),
        sa.CheckConstraint(
            "length(trim(language)) > 0 AND length(language) <= 2",
            name="ck_notices_text_language",
        ),
    )


def downgrade() -> None:
    # For local disposal of an empty schema only. Preserve populated data.
    if op.get_context().as_sql:
        raise RuntimeError("Offline foundation downgrade cannot verify that the schema is empty.")
    connection = op.get_bind()
    for name in ("rooms", "users", "complaints", "hostel_activities", "fee_ledger", "notices"):
        table = sa.table(name, sa.column("id"))
        if connection.scalar(sa.select(table.c.id).limit(1)) is not None:
            raise RuntimeError("Foundation downgrade requires all six domain tables to be empty.")
    op.drop_table("notices")
    op.drop_table("fee_ledger")
    op.drop_table("hostel_activities")
    op.drop_table("complaints")
    op.drop_table("users")
    op.drop_table("rooms")
