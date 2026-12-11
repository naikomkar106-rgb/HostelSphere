"""Add per-session geofence centers and an explicit early-close timestamp."""

import sqlalchemy as sa
from alembic import op

revision = "0004_attendance_settings"
down_revision = "0003_user_full_name"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hostel_activities", sa.Column("geofence_latitude", sa.Float(), nullable=True))
    op.add_column("hostel_activities", sa.Column("geofence_longitude", sa.Float(), nullable=True))
    op.add_column("hostel_activities", sa.Column("closed_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for field in ("closed_at", "geofence_longitude", "geofence_latitude"):
        op.drop_column("hostel_activities", field)
