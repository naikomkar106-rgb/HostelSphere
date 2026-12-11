"""Room database model."""

from sqlalchemy import CheckConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp


class Room(IdentityTimestamp, Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint(
            "room_type IN ('attached', 'non_attached')",
            name="ck_rooms_room_type",
        ),
        CheckConstraint(
            "capacity > 0 AND capacity = CAST(capacity AS INTEGER)",
            name="ck_rooms_capacity",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_rooms_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(room_number)) > 0 AND length(room_number) <= 32",
            name="ck_rooms_text_room_number",
        ),
        CheckConstraint(
            "length(trim(room_type)) > 0 AND length(room_type) <= 12",
            name="ck_rooms_text_room_type",
        ),
        UniqueConstraint("hostel_code", "room_number", name="uq_rooms_hostel_code_room_number"),
    )

    hostel_code = mapped_column(String(32), nullable=False)
    room_number = mapped_column(String(32), nullable=False)
    room_type = mapped_column(String(12), nullable=False)
    capacity = mapped_column(Integer, nullable=False)
