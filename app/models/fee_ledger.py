"""FeeLedger database model."""

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp


class FeeLedger(IdentityTimestamp, Base):
    __tablename__ = "fee_ledger"
    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0 AND amount_paise = CAST(amount_paise AS BIGINT)",
            name="ck_fee_ledger_amount",
        ),
        CheckConstraint(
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
        CheckConstraint(
            "length(trim(entry_kind)) > 0 AND length(entry_kind) <= 12",
            name="ck_fee_ledger_text_entry_kind",
        ),
        CheckConstraint(
            "length(trim(hostel_code)) > 0 AND length(hostel_code) <= 32",
            name="ck_fee_ledger_text_hostel_code",
        ),
        CheckConstraint(
            "length(trim(assessed_room_type)) > 0 AND length(assessed_room_type) <= 12",
            name="ck_fee_ledger_text_assessed_room_type",
        ),
        CheckConstraint(
            "length(trim(simulation_ref)) > 0 AND length(simulation_ref) <= 80",
            name="ck_fee_ledger_text_simulation_ref",
        ),
        UniqueConstraint("student_id", "academic_year_start", name="uq_fee_ledger_student_id_academic_year_start"),
        UniqueConstraint("simulation_ref", name="uq_fee_ledger_simulation_ref"),
        Index("ix_fee_ledger_assessment_id", "assessment_id"),
    )

    entry_kind = mapped_column(String(12), nullable=False)
    student_id = mapped_column(Integer, ForeignKey("users.id", name="fk_fee_ledger_student_id", ondelete="RESTRICT"), nullable=False)
    hostel_code = mapped_column(String(32), nullable=False)
    assessment_id = mapped_column(Integer, ForeignKey("fee_ledger.id", name="fk_fee_ledger_assessment_id", ondelete="RESTRICT"), nullable=True)
    academic_year_start = mapped_column(Integer, nullable=True)
    assessed_room_type = mapped_column(String(12), nullable=True)
    amount_paise = mapped_column(BigInteger, nullable=False)
    simulation_ref = mapped_column(String(80), nullable=True)
