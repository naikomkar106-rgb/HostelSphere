"""Durable sandbox checkout state and its single ledger transaction."""
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp, UTCDateTime


class PaymentOrder(IdentityTimestamp, Base):
    __tablename__ = "payment_orders"
    __table_args__ = (
        UniqueConstraint("reference", name="uq_payment_orders_reference"),
        UniqueConstraint("payment_id", name="uq_payment_orders_payment"),
        CheckConstraint("amount_paise > 0 AND amount_paise = CAST(amount_paise AS BIGINT)", name="ck_payment_orders_amount"),
        CheckConstraint("method IN ('demo_upi', 'qr')", name="ck_payment_orders_method"),
        CheckConstraint("status IN ('pending', 'processing', 'successful', 'failed', 'cancelled', 'expired')",
                        name="ck_payment_orders_status"),
        CheckConstraint("(status = 'successful' AND payment_id IS NOT NULL) OR "
                        "(status <> 'successful' AND payment_id IS NULL)", name="ck_payment_orders_result"),
        CheckConstraint("expires_at > created_at", name="ck_payment_orders_expiry"),
        Index("ix_payment_orders_student_state", "student_id", "status"),
    )

    reference = mapped_column(String(32), nullable=False)
    student_id = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    hostel_code = mapped_column(String(32), nullable=False)
    academic_year_start = mapped_column(Integer, nullable=False)
    assessment_id = mapped_column(ForeignKey("fee_ledger.id", ondelete="RESTRICT"), nullable=False)
    amount_paise = mapped_column(BigInteger, nullable=False)
    method = mapped_column(String(12), nullable=False)
    expires_at = mapped_column(UTCDateTime(), nullable=False)
    status = mapped_column(String(12), nullable=False)
    failure_code = mapped_column(String(20), nullable=True)
    payment_id = mapped_column(ForeignKey("fee_ledger.id", ondelete="RESTRICT"), nullable=True)
