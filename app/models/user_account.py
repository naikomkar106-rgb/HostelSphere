"""UserAccount database model."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, text, true
from sqlalchemy.orm import mapped_column

from app.models.base import Base, BcryptHash, IdentityTimestamp, UTCDateTime


class UserAccount(IdentityTimestamp, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('student', 'warden', 'principal', 'hod', 'admin')",
            name="ck_users_role",
        ),
        CheckConstraint(
            (
                "(role = 'student' AND usn IS NOT NULL AND staff_id IS NULL) OR (role <> 'student' AND usn IS NULL "
                "AND staff_id IS NOT NULL)"
            ),
            name="ck_users_identifier",
        ),
        CheckConstraint(
            (
                "(role = 'student' AND hostel_code IS NOT NULL AND department_code IS NOT NULL) OR (role = 'warden' "
                "AND hostel_code IS NOT NULL AND department_code IS NULL) OR (role = 'hod' AND hostel_code IS NULL "
                "AND department_code IS NOT NULL) OR (role IN ('principal', 'admin') AND hostel_code IS NULL AND "
                "department_code IS NULL)"
            ),
            name="ck_users_scope",
        ),
        CheckConstraint(
            (
                "role = 'student' OR (room_id IS NULL AND preferred_room_type IS NULL AND confirmed_room_type IS "
                "NULL)"
            ),
            name="ck_users_room_fields",
        ),
        CheckConstraint(
            "room_id IS NULL OR confirmed_room_type IS NOT NULL",
            name="ck_users_allocated_type",
        ),
        CheckConstraint(
            "preferred_room_type IN ('attached', 'non_attached')",
            name="ck_users_preferred_type",
        ),
        CheckConstraint(
            "confirmed_room_type IN ('attached', 'non_attached')",
            name="ck_users_confirmed_type",
        ),
        CheckConstraint(
            (
                "(confirmed_room_type IS NULL AND room_type_confirmed_by IS NULL AND room_type_confirmed_at IS "
                "NULL) OR (confirmed_room_type IS NOT NULL AND room_type_confirmed_by IS NOT NULL AND "
                "room_type_confirmed_at IS NOT NULL)"
            ),
            name="ck_users_confirmation",
        ),
        CheckConstraint(
            "length(password_hash) = 60 AND substr(password_hash, 1, 4) IN ('$2a$', '$2b$', '$2y$')",
            name="ck_users_bcrypt_shape",
        ),
        CheckConstraint(
            "length(trim(role)) > 0 AND length(role) <= 12",
            name="ck_users_text_role",
        ),
        CheckConstraint(
            "length(trim(usn)) > 0 AND length(usn) <= 32",
            name="ck_users_text_usn",
        ),
        CheckConstraint(
            "length(trim(staff_id)) > 0 AND length(staff_id) <= 32",
            name="ck_users_text_staff_id",
        ),
        CheckConstraint(
            "length(trim(department_code)) > 0 AND length(department_code) <= 32",
            name="ck_users_text_department_code",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_users_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(preferred_room_type)) > 0 AND length(preferred_room_type) <= 12",
            name="ck_users_text_preferred_room_type",
        ),
        CheckConstraint(
            "length(trim(confirmed_room_type)) > 0 AND length(confirmed_room_type) <= 12",
            name="ck_users_text_confirmed_room_type",
        ),
        CheckConstraint("email = lower(trim(email)) AND length(email) BETWEEN 3 AND 254", name="ck_users_email"),
        CheckConstraint("session_version >= 0", name="ck_users_session_version"),
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("usn", name="uq_users_usn"),
        UniqueConstraint("staff_id", name="uq_users_staff_id"),
        Index("ix_users_room_id", "room_id"),
        Index("ix_users_search_full_name", text("lower(full_name)")),
    )

    role = mapped_column(String(12), nullable=False)
    email = mapped_column(String(254), nullable=True)
    session_version = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    full_name = mapped_column(String(120), nullable=True)
    is_active = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    usn = mapped_column(String(32), nullable=True)
    staff_id = mapped_column(String(32), nullable=True)
    password_hash = mapped_column(BcryptHash(), nullable=False)
    department_code = mapped_column(String(32), nullable=True)
    hostel_code = mapped_column(String(32), nullable=True)
    room_id = mapped_column(Integer, ForeignKey("rooms.id", name="fk_users_room_id", ondelete="RESTRICT"), nullable=True)
    preferred_room_type = mapped_column(String(12), nullable=True)
    confirmed_room_type = mapped_column(String(12), nullable=True)
    room_type_confirmed_by = mapped_column(Integer, ForeignKey("users.id", name="fk_users_room_type_confirmed_by", ondelete="RESTRICT"), nullable=True)
    room_type_confirmed_at = mapped_column(UTCDateTime(), nullable=True)
