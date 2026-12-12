"""Notice database model."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp, UTCDateTime


class Notice(IdentityTimestamp, Base):
    __tablename__ = "notices"
    __table_args__ = (
        CheckConstraint("ai_assisted IN (true, false)", name="ck_notices_ai_boolean"),
        CheckConstraint(
            "language IN ('en', 'hi', 'mr', 'kn')",
            name="ck_notices_language",
        ),
        CheckConstraint(
            (
                "(approved_by_id IS NULL AND approved_at IS NULL) OR (approved_by_id IS NOT NULL AND approved_at IS "
                "NOT NULL)"
            ),
            name="ck_notices_approval",
        ),
        CheckConstraint(
            "published_at IS NULL OR (approved_at IS NOT NULL AND published_at >= approved_at)",
            name="ck_notices_publication",
        ),
        CheckConstraint(
            "withdrawn_at IS NULL OR (published_at IS NOT NULL AND withdrawn_at >= published_at)",
            name="ck_notices_withdrawal",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_notices_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200",
            name="ck_notices_text_title",
        ),
        CheckConstraint(
            "length(trim(body)) > 0",
            name="ck_notices_text_body",
        ),
        CheckConstraint(
            "length(trim(language)) > 0 AND length(language) <= 2",
            name="ck_notices_text_language",
        ),
        UniqueConstraint("supersedes_id", name="uq_notices_supersedes_id"),
    )

    hostel_code = mapped_column(String(32), nullable=False)
    department_code = mapped_column(String(32), nullable=True)
    author_id = mapped_column(Integer, ForeignKey("users.id", name="fk_notices_author_id", ondelete="RESTRICT"), nullable=False)
    supersedes_id = mapped_column(Integer, ForeignKey("notices.id", name="fk_notices_supersedes_id", ondelete="RESTRICT"), nullable=True)
    title = mapped_column(String(200), nullable=False)
    body = mapped_column(Text, nullable=False)
    language = mapped_column(String(2), nullable=False)
    ai_assisted = mapped_column(Boolean, nullable=False)
    approved_by_id = mapped_column(Integer, ForeignKey("users.id", name="fk_notices_approved_by_id", ondelete="RESTRICT"), nullable=True)
    approved_at = mapped_column(UTCDateTime(), nullable=True)
    published_at = mapped_column(UTCDateTime(), nullable=True)
    withdrawn_at = mapped_column(UTCDateTime(), nullable=True)
