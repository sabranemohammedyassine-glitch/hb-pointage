from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.modules.anomalies.schemas import AnomalyQueueRow
from app.modules.attendance.schemas import AttendanceDayOut, PeriodTotalsOut


class TodayCounts(BaseModel):
    """Today's tiles (FR-DSH-01)."""

    expected: int = 0
    present: int = 0
    exited: int = 0
    absent: int = 0
    not_arrived: int = 0
    late: int = 0
    anomaly: int = 0
    excused: int = 0


class DashboardTodayOut(BaseModel):
    date: date
    generated_at: datetime
    counts: TodayCounts
    anomaly_days: list[AnomalyQueueRow] = Field(default_factory=list)


class CategoryInfo(BaseModel):
    code: str
    label: str
    premium_pct: Decimal


class DaySeries(BaseModel):
    date: date
    normal_min: int = 0
    ot_candidate_min: int = 0
    ot_retained_min: int = 0
    late_retained_min: int = 0
    present: int = 0
    absent: int = 0


class TotalsBlock(BaseModel):
    """Period totals (FR-DSH-04). Retained overtime counts only approved or automatic
    overtime (FR-VAL-05)."""

    employees: int = 0
    days: int = 0
    worked_days: int = 0
    absent_days: int = 0
    excused_days: int = 0
    gross_min: int = 0
    net_min: int = 0
    normal_min: int = 0
    ot_candidate_min: int = 0
    ot_retained_min: int = 0
    ot_pending_min: int = 0
    late_retained_min: int = 0
    early_retained_min: int = 0
    open_anomalies: int = 0
    ot_candidate_by_category: dict[str, int] = Field(default_factory=dict)
    ot_retained_by_category: dict[str, int] = Field(default_factory=dict)


class DashboardTotalsOut(BaseModel):
    date_from: date
    date_to: date
    totals: TotalsBlock
    categories: list[CategoryInfo]
    series: list[DaySeries]


class HistoryOut(BaseModel):
    """Employee history (FR-DSH-05): daily detail and weekly/monthly totals."""

    employee_id: int
    employee_name: str
    matricule: str
    date_from: date
    date_to: date
    days: list[AttendanceDayOut]
    weeks: list[PeriodTotalsOut]
    months: list[PeriodTotalsOut]
    totals: TotalsBlock
