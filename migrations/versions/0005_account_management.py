"""Enable administrative account management and append-only audit history."""

from alembic import op
import sqlalchemy as sa

revision = "0005_account_management"
down_revision = "0004_attendance_settings"
branch_labels = None
depends_on = None

OLD_ROLE = "role IN ('student', 'warden', 'principal', 'hod')"
SCOPE = (
    "(role = 'student' AND hostel_code IS NOT NULL AND department_code IS NOT NULL) OR "
    "(role = 'warden' AND hostel_code IS NOT NULL AND department_code IS NULL) OR "
    "(role = 'hod' AND hostel_code IS NULL AND department_code IS NOT NULL) OR "
    "(role IN ({campus_roles}) AND hostel_code IS NULL AND department_code IS NULL)"
)


def upgrade():
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("email", sa.String(254)))
        batch.add_column(sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
        batch.drop_constraint("ck_users_role", type_="check")
        batch.drop_constraint("ck_users_scope", type_="check")
        batch.create_check_constraint("ck_users_role", OLD_ROLE[:-1] + ", 'admin')")
        batch.create_check_constraint("ck_users_scope", SCOPE.format(campus_roles="'principal', 'admin'"))
        batch.create_check_constraint("ck_users_email", "email = lower(trim(email)) AND length(email) BETWEEN 3 AND 254")
        batch.create_check_constraint("ck_users_session_version", "session_version >= 0")
        batch.create_unique_constraint("uq_users_email", ["email"])
    op.create_table(
        "account_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.CheckConstraint("action IN ('bootstrap', 'create', 'edit', 'reset', 'password_change')",
                           name="ck_account_audits_action"),
        sa.CheckConstraint("(action = 'bootstrap' AND actor_id IS NULL) OR "
                           "(action <> 'bootstrap' AND actor_id IS NOT NULL)",
                           name="ck_account_audits_actor"),
    )
    op.create_index("ix_account_audits_target_id", "account_audits", ["target_id"])


def downgrade():
    raise RuntimeError("Account management downgrade requires an operator-reviewed backup restore.")
