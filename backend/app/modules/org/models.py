from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin

SITE_TYPES = (
    "HEAD_OFFICE",
    "AGENCY",
    "DEPOT",
    "CONSTRUCTION_SITE",
    "OPERATIONAL_UNIT",
    "RESIDENCE",
)
OUT_OF_ZONE_POLICIES = ("BLOCK", "ACCEPT_WITH_ANOMALY")
ASSIGNMENT_KINDS = ("PRINCIPAL", "TEMPORARY")
ROLES = ("SUPER_ADMIN", "COMPANY_ADMIN", "HR", "MANAGER")
SCOPE_TYPES = ("SITE", "TEAM")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Company(IdMixin, TimestampMixin, Base):
    __tablename__ = "company"

    name: Mapped[str] = mapped_column(Text)
    ice: Mapped[str | None] = mapped_column(Text)
    rc: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(Text, server_default="Africa/Casablanca")
    default_rule_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("rule_set.id", ondelete="RESTRICT", use_alter=True)
    )
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Site(IdMixin, TimestampMixin, Base):
    __tablename__ = "site"
    __table_args__ = (
        CheckConstraint(_in("site_type", SITE_TYPES), name="site_type"),
        CheckConstraint(
            f"out_of_zone_policy IS NULL OR {_in('out_of_zone_policy', OUT_OF_ZONE_POLICIES)}",
            name="out_of_zone_policy",
        ),
        CheckConstraint("lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180", name="lat_lng"),
        CheckConstraint("radius_m > 0", name="radius_positive"),
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    site_type: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[int] = mapped_column(Integer)
    timezone: Mapped[str] = mapped_column(Text, server_default="Africa/Casablanca")
    default_schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("schedule.id", ondelete="RESTRICT", use_alter=True)
    )
    out_of_zone_policy: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Employee(IdMixin, TimestampMixin, Base):
    __tablename__ = "employee"
    __table_args__ = (UniqueConstraint("company_id", "matricule", name="uq_employee_matricule"),)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    matricule: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str] = mapped_column(Text)
    first_name: Mapped[str] = mapped_column(Text)
    job_title: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    hire_date: Mapped[date | None] = mapped_column(Date)
    email: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    mobile_login: Mapped[str | None] = mapped_column(Text, unique=True)
    pin_hash: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Assignment(IdMixin, TimestampMixin, Base):
    """Employee ↔ site over a validity period (FR-ORG-04/05)."""

    __tablename__ = "assignment"
    __table_args__ = (
        CheckConstraint(_in("kind", ASSIGNMENT_KINDS), name="kind"),
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="period"),
        # DR-04: no overlapping principal assignments for the same employee.
        ExcludeConstraint(
            (text("employee_id"), "="),
            (text("daterange(valid_from, valid_to, '[]')"), "&&"),
            name="ex_assignment_principal_overlap",
            using="gist",
            where=text("kind = 'PRINCIPAL'"),
        ),
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    site_id: Mapped[int] = mapped_column(ForeignKey("site.id", ondelete="RESTRICT"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)


class Team(IdMixin, TimestampMixin, Base):
    __tablename__ = "team"

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class TeamMember(IdMixin, TimestampMixin, Base):
    __tablename__ = "team_member"
    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="period"),
        ExcludeConstraint(
            (text("team_id"), "="),
            (text("employee_id"), "="),
            (text("daterange(valid_from, valid_to, '[]')"), "&&"),
            name="ex_team_member_overlap",
            using="gist",
        ),
    )

    team_id: Mapped[int] = mapped_column(ForeignKey("team.id", ondelete="RESTRICT"), index=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)


class AppUser(IdMixin, TimestampMixin, Base):
    """Web account (Super-Admin, Company Admin, HR, Manager)."""

    __tablename__ = "app_user"
    __table_args__ = (
        CheckConstraint(
            f"roles <@ ARRAY[{', '.join(repr(r) for r in ROLES)}]::text[]"
            " AND cardinality(roles) > 0",
            name="roles",
        ),
        CheckConstraint(
            "company_id IS NOT NULL OR roles = ARRAY['SUPER_ADMIN']::text[]",
            name="company_required",
        ),
    )

    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    email: Mapped[str] = mapped_column(String, unique=True)
    full_name: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    roles: Mapped[list[str]] = mapped_column(ARRAY(Text))
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employee.id", ondelete="RESTRICT"))
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class UserScope(IdMixin, Base):
    """Sites / teams a Manager is responsible for (FR-ORG-07, FR-AUT-04)."""

    __tablename__ = "user_scope"
    __table_args__ = (
        CheckConstraint(_in("scope_type", SCOPE_TYPES), name="scope_type"),
        UniqueConstraint("user_id", "scope_type", "scope_id", name="uq_user_scope"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    scope_type: Mapped[str] = mapped_column(Text)
    scope_id: Mapped[int] = mapped_column(BigInteger)
