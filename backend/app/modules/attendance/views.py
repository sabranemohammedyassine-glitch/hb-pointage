"""Serialisation of attendance days shared by the attendance, anomaly and reporting
endpoints."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import schemas as s
from app.modules.attendance.models import Anomaly, AttendanceDay
from app.modules.org.models import Employee


def day_out(db: Session, day: AttendanceDay, emp: Employee | None = None) -> s.AttendanceDayOut:
    """A day with its employee and its current (not auto-cleared) anomalies."""
    emp = emp or db.get(Employee, day.employee_id)
    out = s.AttendanceDayOut.model_validate(day)
    if emp is not None:
        out.employee_name, out.matricule = f"{emp.last_name} {emp.first_name}", emp.matricule
    out.anomalies = [
        s.AnomalyOut.model_validate(a)
        for a in db.scalars(
            select(Anomaly)
            .where(Anomaly.attendance_day_id == day.id, Anomaly.status != "AUTO_CLEARED")
            .order_by(Anomaly.id)
        )
    ]
    return out
