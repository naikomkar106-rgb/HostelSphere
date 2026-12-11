"""Add optional user names and name only the reserved synthetic demo accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0003_user_full_name"
down_revision = "0002_user_is_active"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(120), nullable=True))
    users = sa.table(
        "users", sa.column("role", sa.String()), sa.column("usn", sa.String()),
        sa.column("staff_id", sa.String()), sa.column("hostel_code", sa.String()),
        sa.column("department_code", sa.String()), sa.column("full_name", sa.String()),
    )
    for role, usn, staff, hostel, department, name in (
        ("student", "DEMO-STUDENT-001", None, "DEMO-HOSTEL", "DEMO-DEPT", "Demo Student"),
        ("warden", None, "DEMO-WARDEN-001", "DEMO-HOSTEL", None, "Demo Warden"),
        ("principal", None, "DEMO-PRINCIPAL-001", None, None, "Demo Principal"),
        ("hod", None, "DEMO-HOD-001", None, "DEMO-DEPT", "Demo HOD"),
    ):
        op.execute(users.update().where(
            users.c.role == role, users.c.usn == usn, users.c.staff_id == staff,
            users.c.hostel_code == hostel, users.c.department_code == department,
            users.c.full_name.is_(None),
        ).values(full_name=name))


def downgrade() -> None:
    op.drop_column("users", "full_name")
