"""Add durable sandbox orders and academic-year settings without rewriting users."""
from alembic import op
import sqlalchemy as sa

revision = "0006_hostel_operations"
down_revision = "0005_account_management"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("notices", sa.Column("department_code", sa.String(32)))
    op.create_table(
        "hostel_settings",
        sa.Column("hostel_code", sa.String(32), primary_key=True),
        sa.Column("academic_year_start", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("academic_year_start BETWEEN 1900 AND 9998", name="ck_hostel_settings_year"),
    )
    op.create_table(
        "payment_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("reference", sa.String(32), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("hostel_code", sa.String(32), nullable=False),
        sa.Column("academic_year_start", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("fee_ledger.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("method", sa.String(12), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("failure_code", sa.String(20)),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("fee_ledger.id", ondelete="RESTRICT")),
        sa.UniqueConstraint("reference", name="uq_payment_orders_reference"),
        sa.UniqueConstraint("payment_id", name="uq_payment_orders_payment"),
        sa.CheckConstraint("amount_paise > 0 AND amount_paise = CAST(amount_paise AS BIGINT)", name="ck_payment_orders_amount"),
        sa.CheckConstraint("method IN ('demo_upi', 'qr')", name="ck_payment_orders_method"),
        sa.CheckConstraint("status IN ('pending', 'processing', 'successful', 'failed', 'cancelled', 'expired')",
                           name="ck_payment_orders_status"),
        sa.CheckConstraint("(status = 'successful' AND payment_id IS NOT NULL) OR "
                           "(status <> 'successful' AND payment_id IS NULL)", name="ck_payment_orders_result"),
        sa.CheckConstraint("expires_at > created_at", name="ck_payment_orders_expiry"),
    )
    op.create_index("ix_payment_orders_student_state", "payment_orders", ["student_id", "status"])
    op.create_index("ix_users_search_full_name", "users", [sa.text("lower(full_name)")])


def downgrade():
    raise RuntimeError("Restore an operator-reviewed backup to remove persistent payment orders.")
