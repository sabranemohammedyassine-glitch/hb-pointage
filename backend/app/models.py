"""Import every ORM model so that metadata is complete (Alembic, tests)."""

from app.modules.attendance.models import (
    Anomaly,
    AttendanceDay,
    Correction,
    OtValidation,
    PeriodLock,
    RecalcQueue,
)
from app.modules.audit.models import AuditLog
from app.modules.auth.models import Device, RefreshToken
from app.modules.org.models import (
    AppUser,
    Assignment,
    Company,
    Employee,
    Site,
    Team,
    TeamMember,
    UserScope,
)
from app.modules.planning.models import (
    Absence,
    Holiday,
    Schedule,
    ScheduleAssignment,
    ScheduleDay,
    ScheduleException,
)
from app.modules.punch.models import Punch, RejectedPunchAttempt
from app.modules.rules.models import PremiumCategory, RuleSet

__all__ = [
    "Absence",
    "Anomaly",
    "AppUser",
    "Assignment",
    "AttendanceDay",
    "AuditLog",
    "Company",
    "Correction",
    "Device",
    "Employee",
    "Holiday",
    "OtValidation",
    "PeriodLock",
    "PremiumCategory",
    "Punch",
    "RecalcQueue",
    "RefreshToken",
    "RejectedPunchAttempt",
    "RuleSet",
    "Schedule",
    "ScheduleAssignment",
    "ScheduleDay",
    "ScheduleException",
    "Site",
    "Team",
    "TeamMember",
    "UserScope",
]
