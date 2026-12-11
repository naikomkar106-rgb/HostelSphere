"""HostelActivity database model."""

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp, UTCDateTime


class HostelActivity(IdentityTimestamp, Base):
    __tablename__ = "hostel_activities"
    __table_args__ = (
        CheckConstraint(
            (
                "kind IN ('session', 'attendance', 'correction', 'visit', 'visit_checkout_correction', "
                "'complaint_reopen')"
            ),
            name="ck_hostel_activities_kind",
        ),
        CheckConstraint(
            (
                "kind <> 'session' OR (closes_at > opened_at AND qr_expiry_seconds > 0 AND qr_expiry_seconds = "
                "CAST(qr_expiry_seconds AS INTEGER) AND geofence_radius_m > 0 AND geofence_radius_m = "
                "CAST(geofence_radius_m AS INTEGER))"
            ),
            name="ck_hostel_activities_session_values",
        ),
        CheckConstraint(
            "method IN ('qr_gps', 'password')",
            name="ck_hostel_activities_method",
        ),
        CheckConstraint(
            "correction_effect IN ('void', 'reinstate')",
            name="ck_hostel_activities_correction_effect",
        ),
        CheckConstraint(
            "reopen_action IN ('requested', 'approved', 'rejected')",
            name="ck_hostel_activities_reopen_action",
        ),
        CheckConstraint(
            "kind <> 'visit' OR exit_at IS NULL OR exit_at >= entry_at",
            name="ck_hostel_activities_visit_time",
        ),
        CheckConstraint(
            "kind <> 'visit_checkout_correction' OR (corrected_by = actor_id AND corrected_at >= exit_at)",
            name="ck_hostel_activities_checkout_correction",
        ),
        CheckConstraint(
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
        CheckConstraint(
            "length(trim(kind)) > 0 AND length(kind) <= 25",
            name="ck_hostel_activities_text_kind",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_hostel_activities_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(method)) > 0 AND length(method) <= 16",
            name="ck_hostel_activities_text_method",
        ),
        CheckConstraint(
            "length(trim(correction_effect)) > 0 AND length(correction_effect) <= 12",
            name="ck_hostel_activities_text_correction_effect",
        ),
        CheckConstraint(
            "length(trim(correction_reason)) > 0",
            name="ck_hostel_activities_text_correction_reason",
        ),
        CheckConstraint(
            "length(trim(reopen_action)) > 0 AND length(reopen_action) <= 12",
            name="ck_hostel_activities_text_reopen_action",
        ),
        CheckConstraint(
            "length(trim(reopen_event_reason)) > 0",
            name="ck_hostel_activities_text_reopen_event_reason",
        ),
        CheckConstraint(
            "length(trim(visitor_name)) > 0 AND length(visitor_name) <= 120",
            name="ck_hostel_activities_text_visitor_name",
        ),
        CheckConstraint(
            "length(trim(visitor_contact)) > 0 AND length(visitor_contact) <= 80",
            name="ck_hostel_activities_text_visitor_contact",
        ),
        CheckConstraint(
            "length(trim(visit_purpose)) > 0 AND length(visit_purpose) <= 240",
            name="ck_hostel_activities_text_visit_purpose",
        ),
        UniqueConstraint("session_id", "student_id", name="uq_hostel_activities_session_id_student_id"),
        UniqueConstraint("visit_id", name="uq_hostel_activities_visit_id"),
        Index("ix_hostel_activities_attendance_id", "attendance_id"),
        Index("ix_hostel_activities_complaint_id", "complaint_id"),
    )

    kind = mapped_column(String(25), nullable=False)
    hostel_code = mapped_column(String(32), nullable=False)
    student_id = mapped_column(Integer, ForeignKey("users.id", name="fk_hostel_activities_student_id", ondelete="RESTRICT"), nullable=True)
    actor_id = mapped_column(Integer, ForeignKey("users.id", name="fk_hostel_activities_actor_id", ondelete="RESTRICT"), nullable=False)
    session_id = mapped_column(Integer, ForeignKey("hostel_activities.id", name="fk_hostel_activities_session_id", ondelete="RESTRICT"), nullable=True)
    attendance_id = mapped_column(Integer, ForeignKey("hostel_activities.id", name="fk_hostel_activities_attendance_id", ondelete="RESTRICT"), nullable=True)
    opened_at = mapped_column(UTCDateTime(), nullable=True)
    closes_at = mapped_column(UTCDateTime(), nullable=True)
    qr_expiry_seconds = mapped_column(Integer, nullable=True)
    geofence_radius_m = mapped_column(Integer, nullable=True)
    geofence_latitude = mapped_column(Float, nullable=True)
    geofence_longitude = mapped_column(Float, nullable=True)
    closed_at = mapped_column(UTCDateTime(), nullable=True)
    recorded_at = mapped_column(UTCDateTime(), nullable=True)
    method = mapped_column(String(16), nullable=True)
    correction_effect = mapped_column(String(12), nullable=True)
    correction_reason = mapped_column(Text, nullable=True)
    visit_id = mapped_column(Integer, ForeignKey("hostel_activities.id", name="fk_hostel_activities_visit_id", ondelete="RESTRICT"), nullable=True)
    corrected_by = mapped_column(Integer, ForeignKey("users.id", name="fk_hostel_activities_corrected_by", ondelete="RESTRICT"), nullable=True)
    corrected_at = mapped_column(UTCDateTime(), nullable=True)
    complaint_id = mapped_column(Integer, ForeignKey("complaints.id", name="fk_hostel_activities_complaint_id", ondelete="RESTRICT"), nullable=True)
    reopen_action = mapped_column(String(12), nullable=True)
    reopen_event_reason = mapped_column(Text, nullable=True)
    visitor_name = mapped_column(String(120), nullable=True)
    visitor_contact = mapped_column(String(80), nullable=True)
    visit_purpose = mapped_column(String(240), nullable=True)
    entry_at = mapped_column(UTCDateTime(), nullable=True)
    exit_at = mapped_column(UTCDateTime(), nullable=True)
