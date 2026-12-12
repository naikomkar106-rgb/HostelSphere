"""Per-hostel operational settings, independent of historical records."""
from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import mapped_column

from app.models.base import Base, UTCDateTime


class HostelSettings(Base):
    __tablename__ = "hostel_settings"
    __table_args__ = (CheckConstraint("academic_year_start BETWEEN 1900 AND 9998", name="ck_hostel_settings_year"),)

    hostel_code = mapped_column(String(32), primary_key=True)
    academic_year_start = mapped_column(Integer, nullable=False)
    updated_by = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    updated_at = mapped_column(UTCDateTime(), nullable=False)
