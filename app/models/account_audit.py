"""Account management history without credential or contact values."""

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import mapped_column

from app.models.base import Base, IdentityTimestamp


class AccountAudit(IdentityTimestamp, Base):
    __tablename__ = "account_audits"
    __table_args__ = (
        CheckConstraint("action IN ('bootstrap', 'create', 'edit', 'reset', 'password_change')",
                        name="ck_account_audits_action"),
        CheckConstraint("(action = 'bootstrap' AND actor_id IS NULL) OR "
                        "(action <> 'bootstrap' AND actor_id IS NOT NULL)",
                        name="ck_account_audits_actor"),
        Index("ix_account_audits_target_id", "target_id"),
    )

    actor_id = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"))
    target_id = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action = mapped_column(String(24), nullable=False)
    details = mapped_column(JSON, nullable=False)
