"""Complaint database model."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, false
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp, UTCDateTime


class Complaint(IdentityTimestamp, Base):
    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint("ai_assisted IN (true, false)", name="ck_complaints_ai_boolean"),
        CheckConstraint("reopen_requested IN (true, false)", name="ck_complaints_reopen_boolean"),
        CheckConstraint(
            "category IN ('electrical', 'plumbing', 'cleanliness', 'internet', 'furniture', 'safety', 'other')",
            name="ck_complaints_category",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_complaints_priority",
        ),
        CheckConstraint(
            "status IN ('submitted', 'acknowledged', 'in_progress', 'resolved', 'reopened')",
            name="ck_complaints_status",
        ),
        CheckConstraint(
            (
                "(ai_assisted AND student_approved_at IS NOT NULL) OR (NOT ai_assisted AND student_approved_at IS "
                "NULL)"
            ),
            name="ck_complaints_student_approval",
        ),
        CheckConstraint(
            (
                "(solution_reviewed_by_id IS NULL AND solution_reviewed_at IS NULL) OR (solution_reviewed_by_id IS "
                "NOT NULL AND solution_reviewed_at IS NOT NULL AND suggested_solution IS NOT NULL)"
            ),
            name="ck_complaints_solution_review",
        ),
        CheckConstraint(
            (
                "(status = 'resolved' AND resolved_by_id IS NOT NULL AND resolved_at IS NOT NULL) OR (status <> "
                "'resolved' AND resolved_by_id IS NULL AND resolved_at IS NULL)"
            ),
            name="ck_complaints_resolution",
        ),
        CheckConstraint(
            "reopen_decision IN ('approved', 'rejected')",
            name="ck_complaints_reopen_decision",
        ),
        CheckConstraint(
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
        CheckConstraint(
            "status <> 'reopened' OR (reopen_decision IS NOT NULL AND reopen_decision = 'approved')",
            name="ck_complaints_reopened_requires_approval",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_complaints_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200",
            name="ck_complaints_text_title",
        ),
        CheckConstraint(
            "length(trim(description)) > 0",
            name="ck_complaints_text_description",
        ),
        CheckConstraint(
            "length(trim(category)) > 0 AND length(category) <= 16",
            name="ck_complaints_text_category",
        ),
        CheckConstraint(
            "length(trim(priority)) > 0 AND length(priority) <= 8",
            name="ck_complaints_text_priority",
        ),
        CheckConstraint(
            "length(trim(status)) > 0 AND length(status) <= 16",
            name="ck_complaints_text_status",
        ),
        CheckConstraint(
            "length(trim(suggested_solution)) > 0",
            name="ck_complaints_text_suggested_solution",
        ),
        CheckConstraint(
            "length(trim(reopen_reason)) > 0",
            name="ck_complaints_text_reopen_reason",
        ),
        CheckConstraint(
            "length(trim(reopen_decision)) > 0 AND length(reopen_decision) <= 8",
            name="ck_complaints_text_reopen_decision",
        ),
    )

    student_id = mapped_column(Integer, ForeignKey("users.id", name="fk_complaints_student_id", ondelete="RESTRICT"), nullable=False)
    hostel_code = mapped_column(String(32), nullable=False)
    title = mapped_column(String(200), nullable=False)
    description = mapped_column(Text, nullable=False)
    category = mapped_column(String(16), nullable=False)
    priority = mapped_column(String(8), nullable=False)
    status = mapped_column(String(16), nullable=False, server_default='submitted')
    ai_assisted = mapped_column(Boolean, nullable=False)
    student_approved_at = mapped_column(UTCDateTime(), nullable=True)
    suggested_solution = mapped_column(Text, nullable=True)
    solution_reviewed_by_id = mapped_column(Integer, ForeignKey("users.id", name="fk_complaints_solution_reviewed_by_id", ondelete="RESTRICT"), nullable=True)
    solution_reviewed_at = mapped_column(UTCDateTime(), nullable=True)
    resolved_by_id = mapped_column(Integer, ForeignKey("users.id", name="fk_complaints_resolved_by_id", ondelete="RESTRICT"), nullable=True)
    resolved_at = mapped_column(UTCDateTime(), nullable=True)
    reopen_requested = mapped_column(Boolean, nullable=False, server_default=false())
    reopen_reason = mapped_column(Text, nullable=True)
    reopen_requested_at = mapped_column(UTCDateTime(), nullable=True)
    reopen_decision = mapped_column(String(8), nullable=True)
    reopen_decided_by = mapped_column(Integer, ForeignKey("users.id", name="fk_complaints_reopen_decided_by", ondelete="RESTRICT"), nullable=True)
    reopen_decided_at = mapped_column(UTCDateTime(), nullable=True)
