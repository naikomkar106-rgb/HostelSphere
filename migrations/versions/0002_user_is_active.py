"""Add persisted account activation status without rewriting existing accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0002_user_is_active"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    if op.get_context().as_sql:
        raise RuntimeError("Offline downgrade cannot verify account activation status.")
    users = sa.table("users", sa.column("is_active", sa.Boolean()))
    inactive = sa.select(sa.literal(1)).select_from(users).where(users.c.is_active.is_(False))
    if op.get_bind().scalar(inactive.limit(1)) is not None:
        raise RuntimeError("Downgrade would discard inactive account status.")
    op.drop_column("users", "is_active")
