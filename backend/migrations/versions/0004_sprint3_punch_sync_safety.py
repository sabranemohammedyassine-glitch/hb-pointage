"""Sprint 3 schema: device consent, rejected-attempt listing index

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NFR-LEG-03 / DE-SEC-08: when the employee accepted the privacy notice on this phone.
    op.add_column("device", sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_rejected_punch_attempt_attempted_at", "rejected_punch_attempt", ["attempted_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_rejected_punch_attempt_attempted_at", table_name="rejected_punch_attempt")
    op.drop_column("device", "consent_at")
