"""Sprint 2 schema: planning, rule sets, attendance days, recalculation queue

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "holiday",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_holiday_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_holiday")),
        sa.UniqueConstraint("company_id", "day", name="uq_holiday_day"),
    )
    op.create_table(
        "rule_set",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("overtime_mode", sa.Text(), server_default="NET_SURPLUS", nullable=False),
        sa.Column("late_mode", sa.Text(), server_default="FULL", nullable=False),
        sa.Column("ot_validation", sa.Text(), server_default="REQUIRES_VALIDATION", nullable=False),
        sa.Column("validation_levels", sa.Integer(), server_default="1", nullable=False),
        sa.Column("weekly_base_min", sa.Integer(), server_default="2640", nullable=False),
        sa.Column("monthly_base_min", sa.Integer(), server_default="11460", nullable=False),
        sa.Column("daily_max_normal_min", sa.Integer(), nullable=True),
        sa.Column("night_start", sa.Time(), server_default="21:00", nullable=False),
        sa.Column("night_end", sa.Time(), server_default="06:00", nullable=False),
        sa.Column("rest_weekday", sa.Integer(), server_default="7", nullable=False),
        sa.Column("below_threshold_policy", sa.Text(), server_default="DROP", nullable=False),
        sa.Column(
            "no_schedule_policy", sa.Text(), server_default="SURPLUS_PENDING", nullable=False
        ),
        sa.Column("holiday_work_mode", sa.Text(), server_default="OVERTIME", nullable=False),
        sa.Column(
            "manager_can_correct", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("gps_policy", sa.Text(), server_default="ACCEPT_WITH_ANOMALY", nullable=False),
        sa.Column("gps_max_accuracy_m", sa.Integer(), server_default="100", nullable=False),
        sa.Column(
            "out_of_zone_policy", sa.Text(), server_default="ACCEPT_WITH_ANOMALY", nullable=False
        ),
        sa.Column(
            "auto_exit_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("auto_exit_grace_min", sa.Integer(), server_default="10", nullable=False),
        sa.Column("auto_exit_confirmations", sa.Integer(), server_default="3", nullable=False),
        sa.Column("safety_close_policy", sa.Text(), server_default="PLANNED_END", nullable=False),
        sa.Column("max_shift_minutes", sa.Integer(), server_default="960", nullable=False),
        sa.Column("attach_early_min", sa.Integer(), server_default="240", nullable=False),
        sa.Column("duplicate_window_sec", sa.Integer(), server_default="120", nullable=False),
        sa.Column("offline_max_age_h", sa.Integer(), server_default="72", nullable=False),
        sa.Column("clock_drift_threshold_sec", sa.Integer(), server_default="300", nullable=False),
        sa.Column(
            "effective_from",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "below_threshold_policy IN ('DROP', 'UNTRACKED')",
            name=op.f("ck_rule_set_below_threshold_policy"),
        ),
        sa.CheckConstraint(
            "gps_policy IN ('ACCEPT_WITH_ANOMALY', 'REFUSE')", name=op.f("ck_rule_set_gps_policy")
        ),
        sa.CheckConstraint(
            "holiday_work_mode IN ('OVERTIME', 'WORKED_HOLIDAY')",
            name=op.f("ck_rule_set_holiday_work_mode"),
        ),
        sa.CheckConstraint(
            "late_mode IN ('FULL', 'MINUS_TOLERANCE')", name=op.f("ck_rule_set_late_mode")
        ),
        sa.CheckConstraint(
            "no_schedule_policy IN ('SURPLUS_PENDING', 'NORMAL')",
            name=op.f("ck_rule_set_no_schedule_policy"),
        ),
        sa.CheckConstraint(
            "ot_validation IN ('AUTOMATIC', 'REQUIRES_VALIDATION')",
            name=op.f("ck_rule_set_ot_validation"),
        ),
        sa.CheckConstraint(
            "out_of_zone_policy IN ('BLOCK', 'ACCEPT_WITH_ANOMALY')",
            name=op.f("ck_rule_set_out_of_zone_policy"),
        ),
        sa.CheckConstraint(
            "overtime_mode IN ('NET_SURPLUS', 'AFTER_SCHEDULED_END')",
            name=op.f("ck_rule_set_overtime_mode"),
        ),
        sa.CheckConstraint(
            "safety_close_policy IN ('PLANNED_END', 'LAST_KNOWN_INSIDE', 'NONE')",
            name=op.f("ck_rule_set_safety_close_policy"),
        ),
        sa.CheckConstraint("rest_weekday BETWEEN 1 AND 7", name=op.f("ck_rule_set_rest_weekday")),
        sa.CheckConstraint(
            "validation_levels BETWEEN 1 AND 2", name=op.f("ck_rule_set_validation_levels")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_rule_set_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rule_set")),
        sa.UniqueConstraint("company_id", "version", name="uq_rule_set_version"),
    )
    op.create_index(op.f("ix_rule_set_company_id"), "rule_set", ["company_id"], unique=False)
    op.create_table(
        "absence",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("absence_type", sa.Text(), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.text("employee_id"), "="),
            (sa.text("daterange(date_from, date_to, '[]')"), "&&"),
            where=sa.text("active"),
            using="gist",
            name="ex_absence_overlap",
        ),
        sa.CheckConstraint(
            "absence_type IN ('LEAVE', 'SICK', 'MISSION', 'TRAINING', 'OTHER')",
            name=op.f("ck_absence_absence_type"),
        ),
        sa.CheckConstraint("date_to >= date_from", name=op.f("ck_absence_period")),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_absence_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employee.id"],
            name=op.f("fk_absence_employee_id_employee"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_absence")),
    )
    op.create_index(op.f("ix_absence_company_id"), "absence", ["company_id"], unique=False)
    op.create_index(op.f("ix_absence_employee_id"), "absence", ["employee_id"], unique=False)
    op.create_table(
        "premium_category",
        sa.Column("rule_set_id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("day_kind", sa.Text(), nullable=False),
        sa.Column("band", sa.Text(), nullable=False),
        sa.Column("premium_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("band IN ('DAY', 'NIGHT')", name=op.f("ck_premium_category_band")),
        sa.CheckConstraint(
            "day_kind IN ('WORKDAY', 'REST', 'HOLIDAY')", name=op.f("ck_premium_category_day_kind")
        ),
        sa.CheckConstraint("premium_pct >= 0", name=op.f("ck_premium_category_premium_pct")),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["rule_set.id"],
            name=op.f("fk_premium_category_rule_set_id_rule_set"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_premium_category")),
        sa.UniqueConstraint("rule_set_id", "code", name="uq_premium_category_code"),
        sa.UniqueConstraint(
            "rule_set_id", "day_kind", "band", name="uq_premium_category_kind_band"
        ),
    )
    op.create_index(
        op.f("ix_premium_category_rule_set_id"), "premium_category", ["rule_set_id"], unique=False
    )
    op.create_table(
        "recalc_queue",
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "enqueued_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employee.id"],
            name=op.f("fk_recalc_queue_employee_id_employee"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recalc_queue")),
        sa.UniqueConstraint("employee_id", "work_date", name="uq_recalc_queue_employee_date"),
    )
    op.create_table(
        "schedule",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("schedule_type", sa.Text(), nullable=False),
        sa.Column("rule_set_id", sa.BigInteger(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("rotation_slots", sa.Integer(), nullable=True),
        sa.Column("rotation_slot_days", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "schedule_type <> 'SHIFT' OR (rotation_slots > 0 AND rotation_slot_days > 0)",
            name=op.f("ck_schedule_shift_rotation"),
        ),
        sa.CheckConstraint(
            "schedule_type IN ('FIXED', 'VARIABLE', 'SHIFT', 'SITE_DEFAULT', 'EXCEPTION')",
            name=op.f("ck_schedule_schedule_type"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_schedule_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["rule_set.id"],
            name=op.f("fk_schedule_rule_set_id_rule_set"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule")),
    )
    op.create_index(op.f("ix_schedule_company_id"), "schedule", ["company_id"], unique=False)
    op.create_table(
        "attendance_day",
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("site_id", sa.BigInteger(), nullable=True),
        sa.Column("schedule_id", sa.BigInteger(), nullable=True),
        sa.Column("schedule_version", sa.Integer(), nullable=True),
        sa.Column("rule_set_id", sa.BigInteger(), nullable=True),
        sa.Column("rule_set_version", sa.Integer(), nullable=True),
        sa.Column("day_kind", sa.Text(), nullable=False),
        sa.Column("expected_in", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_out", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_in", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_out", sa.DateTime(timezone=True), nullable=True),
        sa.Column("late_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("late_retained_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("early_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("early_retained_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("gross_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("break_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("net_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("target_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("normal_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("surplus_net_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("after_end_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ot_candidate_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("untracked_surplus_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ot_retained_min", sa.Integer(), nullable=True),
        sa.Column(
            "ot_by_category",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("validation_status", sa.Text(), nullable=True),
        sa.Column("locked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("input_hash", sa.Text(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_kind IN ('WORKDAY', 'REST', 'HOLIDAY')", name=op.f("ck_attendance_day_day_kind")
        ),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'PRESENT', 'ABSENT', 'EXCUSED', 'OFF', 'CLOSED', 'TO_REVIEW', 'VALID', 'PENDING_VALIDATION', 'LOCKED')",
            name=op.f("ck_attendance_day_status"),
        ),
        sa.CheckConstraint(
            "validation_status IS NULL OR validation_status IN ('NOT_REQUIRED', 'PENDING', 'MANAGER_APPROVED', 'APPROVED', 'REJECTED')",
            name=op.f("ck_attendance_day_validation_status"),
        ),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employee.id"],
            name=op.f("fk_attendance_day_employee_id_employee"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["rule_set.id"],
            name=op.f("fk_attendance_day_rule_set_id_rule_set"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["schedule.id"],
            name=op.f("fk_attendance_day_schedule_id_schedule"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["site.id"],
            name=op.f("fk_attendance_day_site_id_site"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance_day")),
        sa.UniqueConstraint("employee_id", "work_date", name="uq_attendance_day_employee_date"),
    )
    op.create_index(
        "ix_attendance_day_site_date", "attendance_day", ["site_id", "work_date"], unique=False
    )
    op.create_index("ix_attendance_day_status", "attendance_day", ["status"], unique=False)
    op.create_table(
        "period_lock",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("locked_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "locked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.CheckConstraint("extract(day from month) = 1", name=op.f("ck_period_lock_month_start")),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_period_lock_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["locked_by"],
            ["app_user.id"],
            name=op.f("fk_period_lock_locked_by_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_period_lock")),
        sa.UniqueConstraint("company_id", "month", name="uq_period_lock_month"),
    )
    op.create_table(
        "schedule_assignment",
        sa.Column("schedule_id", sa.BigInteger(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("rotation_anchor", sa.Date(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.text("target_type"), "="),
            (sa.text("target_id"), "="),
            (sa.text("daterange(valid_from, valid_to, '[]')"), "&&"),
            using="gist",
            name="ex_schedule_assignment_overlap",
        ),
        sa.CheckConstraint(
            "target_type IN ('EMPLOYEE', 'TEAM', 'SITE')",
            name=op.f("ck_schedule_assignment_target_type"),
        ),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_to >= valid_from", name=op.f("ck_schedule_assignment_period")
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["schedule.id"],
            name=op.f("fk_schedule_assignment_schedule_id_schedule"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_assignment")),
    )
    op.create_index(
        op.f("ix_schedule_assignment_schedule_id"),
        "schedule_assignment",
        ["schedule_id"],
        unique=False,
    )
    op.create_table(
        "schedule_day",
        sa.Column("schedule_id", sa.BigInteger(), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=True),
        sa.Column("rotation_index", sa.Integer(), nullable=True),
        sa.Column("working", sa.Boolean(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("arrival_window_end", sa.Time(), nullable=True),
        sa.Column("target_minutes", sa.Integer(), nullable=True),
        sa.Column("break_mode", sa.Text(), server_default="FIXED", nullable=False),
        sa.Column("break_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("break_min_presence", sa.Integer(), nullable=True),
        sa.Column("tol_late_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tol_early_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ot_threshold_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_close_time", sa.Time(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "break_mode IN ('NONE', 'FIXED', 'RULE')", name=op.f("ck_schedule_day_break_mode")
        ),
        sa.CheckConstraint(
            "(weekday IS NULL) <> (rotation_index IS NULL)", name=op.f("ck_schedule_day_slot")
        ),
        sa.CheckConstraint(
            "NOT working OR (start_time IS NOT NULL AND end_time IS NOT NULL)",
            name=op.f("ck_schedule_day_times"),
        ),
        sa.CheckConstraint(
            "break_minutes >= 0 AND tol_late_min >= 0 AND tol_early_min >= 0 AND ot_threshold_min >= 0",
            name=op.f("ck_schedule_day_non_negative"),
        ),
        sa.CheckConstraint(
            "weekday IS NULL OR weekday BETWEEN 1 AND 7", name=op.f("ck_schedule_day_weekday")
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["schedule.id"],
            name=op.f("fk_schedule_day_schedule_id_schedule"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_day")),
        sa.UniqueConstraint("schedule_id", "rotation_index", name="uq_schedule_day_rotation"),
        sa.UniqueConstraint("schedule_id", "weekday", name="uq_schedule_day_weekday"),
    )
    op.create_index(
        op.f("ix_schedule_day_schedule_id"), "schedule_day", ["schedule_id"], unique=False
    )
    op.create_table(
        "schedule_exception",
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=True),
        sa.Column("team_id", sa.BigInteger(), nullable=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("working", sa.Boolean(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("break_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tol_late_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tol_early_min", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.text("coalesce(employee_id, 0)"), "="),
            (sa.text("coalesce(team_id, 0)"), "="),
            (sa.text("day"), "="),
            where=sa.text("active"),
            using="gist",
            name="ex_schedule_exception_day",
        ),
        sa.CheckConstraint(
            "(employee_id IS NULL) <> (team_id IS NULL)", name=op.f("ck_schedule_exception_target")
        ),
        sa.CheckConstraint(
            "NOT working OR (start_time IS NOT NULL AND end_time IS NOT NULL)",
            name=op.f("ck_schedule_exception_times"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name=op.f("fk_schedule_exception_company_id_company"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employee.id"],
            name=op.f("fk_schedule_exception_employee_id_employee"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["team.id"],
            name=op.f("fk_schedule_exception_team_id_team"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_exception")),
    )
    op.create_index(
        op.f("ix_schedule_exception_company_id"), "schedule_exception", ["company_id"], unique=False
    )
    op.create_index(
        op.f("ix_schedule_exception_employee_id"),
        "schedule_exception",
        ["employee_id"],
        unique=False,
    )
    op.create_table(
        "anomaly",
        sa.Column("attendance_day_id", sa.BigInteger(), nullable=False),
        sa.Column("punch_id", sa.BigInteger(), nullable=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="OPEN", nullable=False),
        sa.Column("resolved_by", sa.BigInteger(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("severity IN ('BLOCKING', 'WARNING')", name=op.f("ck_anomaly_severity")),
        sa.CheckConstraint(
            "status IN ('OPEN', 'RESOLVED', 'AUTO_CLEARED')", name=op.f("ck_anomaly_status")
        ),
        sa.ForeignKeyConstraint(
            ["attendance_day_id"],
            ["attendance_day.id"],
            name=op.f("fk_anomaly_attendance_day_id_attendance_day"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["punch_id"], ["punch.id"], name=op.f("fk_anomaly_punch_id_punch"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["app_user.id"],
            name=op.f("fk_anomaly_resolved_by_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_anomaly")),
    )
    op.create_index(
        op.f("ix_anomaly_attendance_day_id"), "anomaly", ["attendance_day_id"], unique=False
    )
    op.create_index("ix_anomaly_status_code", "anomaly", ["status", "code"], unique=False)
    op.create_foreign_key(
        op.f("fk_company_default_rule_set_id_rule_set"),
        "company",
        "rule_set",
        ["default_rule_set_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_site_default_schedule_id_schedule"),
        "site",
        "schedule",
        ["default_schedule_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_site_default_schedule_id_schedule"), "site", type_="foreignkey")
    op.drop_constraint(
        op.f("fk_company_default_rule_set_id_rule_set"), "company", type_="foreignkey"
    )
    op.drop_index("ix_anomaly_status_code", table_name="anomaly")
    op.drop_index(op.f("ix_anomaly_attendance_day_id"), table_name="anomaly")
    op.drop_table("anomaly")
    op.drop_index(op.f("ix_schedule_exception_employee_id"), table_name="schedule_exception")
    op.drop_index(op.f("ix_schedule_exception_company_id"), table_name="schedule_exception")
    op.drop_table("schedule_exception")
    op.drop_index(op.f("ix_schedule_day_schedule_id"), table_name="schedule_day")
    op.drop_table("schedule_day")
    op.drop_index(op.f("ix_schedule_assignment_schedule_id"), table_name="schedule_assignment")
    op.drop_table("schedule_assignment")
    op.drop_table("period_lock")
    op.drop_index("ix_attendance_day_status", table_name="attendance_day")
    op.drop_index("ix_attendance_day_site_date", table_name="attendance_day")
    op.drop_table("attendance_day")
    op.drop_index(op.f("ix_schedule_company_id"), table_name="schedule")
    op.drop_table("schedule")
    op.drop_table("recalc_queue")
    op.drop_index(op.f("ix_premium_category_rule_set_id"), table_name="premium_category")
    op.drop_table("premium_category")
    op.drop_index(op.f("ix_absence_employee_id"), table_name="absence")
    op.drop_index(op.f("ix_absence_company_id"), table_name="absence")
    op.drop_table("absence")
    op.drop_index(op.f("ix_rule_set_company_id"), table_name="rule_set")
    op.drop_table("rule_set")
    op.drop_table("holiday")
