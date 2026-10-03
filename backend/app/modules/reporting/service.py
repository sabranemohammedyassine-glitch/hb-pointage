"""Dashboard, totals and history (DE-API-09, FR-DSH-01…05, FR-CAL-09).

Every figure is read from the stored attendance days, within the caller's scope and the
report filters; nothing is recalculated here.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Exists, exists, func, select
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.timeutil import today_local, utcnow
from app.engine.aggregator import aggregate
from app.engine.types import DayResult
from app.modules.anomalies import service as anomalies
from app.modules.attendance import loader
from app.modules.attendance.models import Anomaly, AttendanceDay
from app.modules.attendance.schemas import PeriodTotalsOut
from app.modules.attendance.views import day_out
from app.modules.org.models import Company, Employee
from app.modules.reporting import schemas as s
from app.modules.reporting.filters import ReportFilters, filter_days
from app.modules.rules.models import PremiumCategory, RuleSet
from app.modules.rules.service import effective_rule_set

RETAINED = ("NOT_REQUIRED", "APPROVED")
PENDING_OT = ("PENDING", "MANAGER_APPROVED", "MANAGER_REJECTED")
EXITED = ("CLOSED", "VALID", "PENDING_VALIDATION", "TO_REVIEW", "LOCKED")


def retained_min(day: AttendanceDay) -> int:
    """Retained overtime of a day (FR-VAL-05): automatic or approved only."""
    if day.validation_status in RETAINED or day.validation_status is None:
        return day.ot_retained_min or 0
    return 0


def _open_anomaly() -> Exists:
    return exists().where(Anomaly.attendance_day_id == AttendanceDay.id, Anomaly.status == "OPEN")


def today(db: Session, p: Principal, f: ReportFilters) -> s.DashboardTodayOut:
    day = today_local()
    f = ReportFilters(**(f.__dict__ | {"date_from": day, "date_to": day}))
    now = utcnow()
    columns: Any = select(
        AttendanceDay.status,
        AttendanceDay.late_min,
        AttendanceDay.actual_in,
        AttendanceDay.actual_out,
        AttendanceDay.expected_in,
        _open_anomaly(),
    )
    rows = db.execute(
        filter_days(
            columns,
            f,
            p,
        )
    ).all()
    c = s.TodayCounts()
    for status, late, actual_in, actual_out, expected_in, anomaly in rows:
        if status == "OFF":
            continue
        c.expected += status != "EXCUSED"
        c.present += status == "PRESENT"
        c.exited += actual_in is not None and actual_out is not None
        c.absent += status == "ABSENT"
        c.not_arrived += status == "SCHEDULED" and expected_in is not None and expected_in < now
        c.late += late > 0 and actual_in is not None
        c.anomaly += bool(anomaly)
        c.excused += status == "EXCUSED"
    # Anomaly days to process, most recent first (FR-DSH-03).
    recent = ReportFilters(**(f.__dict__ | {"date_from": day - timedelta(days=31)}))
    stmt = filter_days(select(AttendanceDay).where(_open_anomaly()), recent, p)
    days = db.scalars(
        stmt.order_by(AttendanceDay.work_date.desc(), AttendanceDay.employee_id).limit(10)
    )
    return s.DashboardTodayOut(
        date=day,
        generated_at=now,
        counts=c,
        anomaly_days=[anomalies.queue_row(db, d, "OPEN") for d in days],
    )


def open_anomaly_counts(db: Session, day_ids: Sequence[int]) -> Counter[int]:
    if not day_ids:
        return Counter()
    rows = db.execute(
        select(Anomaly.attendance_day_id, func.count())
        .where(Anomaly.attendance_day_id.in_(day_ids), Anomaly.status == "OPEN")
        .group_by(Anomaly.attendance_day_id)
    )
    return Counter(dict(rows.tuples().all()))


def totals_of(days: Iterable[AttendanceDay], open_counts: Counter[int]) -> s.TotalsBlock:
    t = s.TotalsBlock()
    candidate: Counter[str] = Counter()
    retained: Counter[str] = Counter()
    employees: set[int] = set()
    for d in days:
        employees.add(d.employee_id)
        t.days += 1
        t.worked_days += d.gross_min > 0
        t.absent_days += d.status == "ABSENT"
        t.excused_days += d.status == "EXCUSED"
        t.gross_min += d.gross_min
        t.net_min += d.net_min
        t.normal_min += d.normal_min
        t.ot_candidate_min += d.ot_candidate_min
        kept = retained_min(d)
        t.ot_retained_min += kept
        if d.validation_status in PENDING_OT:
            t.ot_pending_min += d.ot_candidate_min
        t.late_retained_min += d.late_retained_min
        t.early_retained_min += d.early_retained_min
        t.open_anomalies += open_counts.get(d.id, 0)
        candidate.update(d.ot_by_category or {})
        if kept:
            retained.update(d.ot_retained_by_category or {})
    t.employees = len(employees)
    t.ot_candidate_by_category = dict(sorted(candidate.items()))
    t.ot_retained_by_category = dict(sorted(retained.items()))
    return t


def categories(db: Session, company_id: int | None) -> list[s.CategoryInfo]:
    """Premium categories of the rule set in force (labels and premium %)."""
    if company_id is None:
        return []
    row = effective_rule_set(db, company_id, utcnow())
    if row is None:
        return []
    return [
        s.CategoryInfo(code=c.code, label=c.label, premium_pct=c.premium_pct)
        for c in db.scalars(
            select(PremiumCategory)
            .where(PremiumCategory.rule_set_id == row.id)
            .order_by(PremiumCategory.id)
        )
    ]


def premium_labels(db: Session, rule_set_ids: Iterable[int | None]) -> dict[str, s.CategoryInfo]:
    """Category code → label and premium %, from the rule-set versions of the days (the
    latest version wins when a code appears in several)."""
    ids = sorted({i for i in rule_set_ids if i is not None})
    if not ids:
        return {}
    out: dict[str, s.CategoryInfo] = {}
    rows = db.execute(
        select(PremiumCategory, RuleSet.version)
        .join(RuleSet, RuleSet.id == PremiumCategory.rule_set_id)
        .where(PremiumCategory.rule_set_id.in_(ids))
        .order_by(RuleSet.version, PremiumCategory.id)
    )
    for c, _ in rows.tuples():
        out[c.code] = s.CategoryInfo(code=c.code, label=c.label, premium_pct=c.premium_pct)
    return out


def load_days(db: Session, p: Principal, f: ReportFilters) -> list[AttendanceDay]:
    stmt = filter_days(select(AttendanceDay), f, p)
    return list(db.scalars(stmt.order_by(AttendanceDay.work_date, AttendanceDay.employee_id)))


def period_totals(db: Session, p: Principal, f: ReportFilters) -> s.DashboardTotalsOut:
    date_from, date_to = f.period()
    days = load_days(db, p, f)
    counts = open_anomaly_counts(db, [d.id for d in days])
    series: dict[date, s.DaySeries] = {}
    for d in days:
        row = series.setdefault(d.work_date, s.DaySeries(date=d.work_date))
        row.normal_min += d.normal_min
        row.ot_candidate_min += d.ot_candidate_min
        row.ot_retained_min += retained_min(d)
        row.late_retained_min += d.late_retained_min
        row.present += d.gross_min > 0
        row.absent += d.status == "ABSENT"
    company_id = f.company_id or p.company_id
    return s.DashboardTotalsOut(
        date_from=date_from,
        date_to=date_to,
        totals=totals_of(days, counts),
        categories=categories(db, company_id),
        series=[series[k] for k in sorted(series)],
    )


def _as_result(day: AttendanceDay) -> DayResult:
    return DayResult(
        work_date=day.work_date,
        day_kind=day.day_kind,  # type: ignore[arg-type]
        status=day.status,  # type: ignore[arg-type]
        gross_min=day.gross_min,
        net_min=day.net_min,
        normal_min=day.normal_min,
        ot_candidate_min=day.ot_candidate_min,
        ot_retained_min=retained_min(day),
        late_retained_min=day.late_retained_min,
        early_retained_min=day.early_retained_min,
        ot_by_category=day.ot_by_category,
    )


def history(
    db: Session, p: Principal, emp: Employee, date_from: date, date_to: date
) -> s.HistoryOut:
    f = ReportFilters(employee_id=emp.id, date_from=date_from, date_to=date_to)
    f.period()
    days = load_days(db, p, f)
    tz = loader.company_tz(db, emp)
    rules = loader.rules_for(db, emp.company_id, None, date_to, tz).rules
    agg = aggregate([_as_result(d) for d in days], rules)

    def period(t: object) -> PeriodTotalsOut:
        return PeriodTotalsOut.model_validate(t, from_attributes=True)

    return s.HistoryOut(
        employee_id=emp.id,
        employee_name=f"{emp.last_name} {emp.first_name}",
        matricule=emp.matricule,
        date_from=date_from,
        date_to=date_to,
        days=[day_out(db, d, emp) for d in reversed(days)],
        weeks=[period(w) for w in agg.weeks],
        months=[period(m) for m in agg.months],
        totals=totals_of(days, open_anomaly_counts(db, [d.id for d in days])),
    )


def company_name(db: Session, company_id: int | None) -> str:
    company = db.get(Company, company_id) if company_id else None
    return company.name if company else ""


def now_local(tz: str) -> datetime:
    return utcnow().astimezone(ZoneInfo(tz))
