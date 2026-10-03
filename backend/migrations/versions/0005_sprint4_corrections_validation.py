"""Sprint 4 schema: corrections, overtime validations, retained categories, retention

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VALIDATION_OLD = "'NOT_REQUIRED', 'PENDING', 'MANAGER_APPROVED', 'APPROVED', 'REJECTED'"
VALIDATION_NEW = (
    "'NOT_REQUIRED', 'PENDING', 'MANAGER_APPROVED', 'MANAGER_REJECTED', 'APPROVED', 'REJECTED'"
)


def _replace_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition)


def upgrade() -> None:
    _replace_check(
        "anomaly", "status", "status IN ('OPEN', 'RESOLVED', 'DISMISSED', 'AUTO_CLEARED')"
    )
    _replace_check(
        "attendance_day",
        "validation_status",
        f"validation_status IS NULL OR validation_status IN ({VALIDATION_NEW})",
    )
    op.add_column(
        "attendance_day",
        sa.Column(
            "ot_retained_by_category",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    # Days already retained (automatic overtime) keep their categories.
    op.execute(
        "UPDATE attendance_day SET ot_retained_by_category = ot_by_category "
        "WHERE ot_retained_min IS NOT NULL AND ot_retained_min = ot_candidate_min"
    )

    op.create_table(
        "correction",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("attendance_day_id", sa.BigInteger(), nullable=False),
        sa.Column("punch_id", sa.BigInteger(), nullable=True),
        sa.Column("anomaly_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("old_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="ACTIVE", nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reverted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("reverted_by", sa.BigInteger(), nullable=True),
        sa.Column("reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "action IN ('ADD_PUNCH', 'ADJUST_TIME', 'NEUTRALIZE', 'CHANGE_SITE', "
            "'MARK_ABSENCE', 'DISMISS_ANOMALY')",
            name=op.f("ck_correction_action"),
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'PENDING_HR', 'REJECTED')", name=op.f("ck_correction_status")
        ),
        sa.CheckConstraint("length(trim(reason)) > 0", name=op.f("ck_correction_reason_required")),
        sa.ForeignKeyConstraint(
            ["attendance_day_id"],
            ["attendance_day.id"],
            name=op.f("fk_correction_attendance_day_id_attendance_day"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["punch_id"],
            ["punch.id"],
            name=op.f("fk_correction_punch_id_punch"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["anomaly_id"],
            ["anomaly.id"],
            name=op.f("fk_correction_anomaly_id_anomaly"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_correction_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["app_user.id"],
            name=op.f("fk_correction_reviewed_by_app_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reverted_by"],
            ["app_user.id"],
            name=op.f("fk_correction_reverted_by_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_correction")),
    )
    op.create_index(op.f("ix_correction_attendance_day_id"), "correction", ["attendance_day_id"])
    op.create_index(op.f("ix_correction_punch_id"), "correction", ["punch_id"])

    op.create_table(
        "ot_validation",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("attendance_day_id", sa.BigInteger(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("candidate_min", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("level IN (1, 2)", name=op.f("ck_ot_validation_level")),
        sa.CheckConstraint(
            "decision IN ('APPROVE', 'ADJUST', 'REJECT')", name=op.f("ck_ot_validation_decision")
        ),
        sa.CheckConstraint("minutes >= 0", name=op.f("ck_ot_validation_minutes")),
        sa.ForeignKeyConstraint(
            ["attendance_day_id"],
            ["attendance_day.id"],
            name=op.f("fk_ot_validation_attendance_day_id_attendance_day"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_ot_validation_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ot_validation")),
    )
    op.create_index(
        op.f("ix_ot_validation_attendance_day_id"), "ot_validation", ["attendance_day_id"]
    )

    # NFR-LEG-04 / DE-JOB-04. `punch` is insert-only for the API role (DE-SEC-06): the
    # retention job clears old positions through this narrow function, run as its owner.
    op.execute(
        """
        CREATE FUNCTION anonymise_positions(before timestamptz) RETURNS integer
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE
          n integer;
          m integer;
        BEGIN
          UPDATE punch SET lat = NULL, lng = NULL, accuracy_m = NULL
           WHERE event_time < before AND (lat IS NOT NULL OR lng IS NOT NULL);
          GET DIAGNOSTICS n = ROW_COUNT;
          UPDATE rejected_punch_attempt SET lat = NULL, lng = NULL, accuracy_m = NULL
           WHERE attempted_at < before AND (lat IS NOT NULL OR lng IS NOT NULL);
          GET DIAGNOSTICS m = ROW_COUNT;
          RETURN n + m;
        END
        $$;
        """
    )
    op.execute("REVOKE ALL ON FUNCTION anonymise_positions(timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION anonymise_positions(timestamptz) TO app_rw")


def downgrade() -> None:
    op.execute("DROP FUNCTION anonymise_positions(timestamptz)")
    op.drop_index(op.f("ix_ot_validation_attendance_day_id"), table_name="ot_validation")
    op.drop_table("ot_validation")
    op.drop_index(op.f("ix_correction_punch_id"), table_name="correction")
    op.drop_index(op.f("ix_correction_attendance_day_id"), table_name="correction")
    op.drop_table("correction")
    op.drop_column("attendance_day", "ot_retained_by_category")
    op.execute(
        "UPDATE attendance_day SET validation_status = 'PENDING' "
        "WHERE validation_status = 'MANAGER_REJECTED'"
    )
    _replace_check(
        "attendance_day",
        "validation_status",
        f"validation_status IS NULL OR validation_status IN ({VALIDATION_OLD})",
    )
    op.execute("UPDATE anomaly SET status = 'OPEN' WHERE status = 'DISMISSED'")
    _replace_check("anomaly", "status", "status IN ('OPEN', 'RESOLVED', 'AUTO_CLEARED')")
