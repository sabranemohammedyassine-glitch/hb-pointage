"""Planning endpoints (DE-API-03). Admins write; HR also writes absences; staff read.
No DELETE (FR-ORG-08): records are deactivated or ended."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import ADMINS, COMPANY_ADMIN, HR, STAFF, SUPER_ADMIN, Principal, require_roles
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible
from app.engine.resolver import resolve
from app.modules.attendance import loader
from app.modules.org.models import Employee
from app.modules.planning import repository as repo
from app.modules.planning import schemas as s
from app.modules.planning import service
from app.modules.planning.models import Absence, Holiday, Schedule, ScheduleException
from app.modules.planning.schemas import AbsenceType, ScheduleType, TargetType

router = APIRouter()

read = require_roles(*STAFF)
admin = require_roles(*ADMINS)
admin_or_hr = require_roles(SUPER_ADMIN, COMPANY_ADMIN, HR)


# --- Schedules ----------------------------------------------------------------


@router.get("/schedules", response_model=Page[s.ScheduleOut], tags=["schedules"])
def list_schedules(
    company_id: int | None = None,
    schedule_type: ScheduleType | None = None,
    active: bool | None = None,
    q: str | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.ScheduleOut]:
    stmt = repo.schedules(p, company_id=company_id, schedule_type=schedule_type, active=active, q=q)
    rows, total = paginate(db, stmt, pg)
    return Page(items=[service.schedule_out(db, r) for r in rows], total=total, **pg.model_dump())


@router.post(
    "/schedules",
    response_model=s.ScheduleOut,
    status_code=status.HTTP_201_CREATED,
    tags=["schedules"],
)
def create_schedule(
    body: s.ScheduleCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.ScheduleOut:
    return service.schedule_out(db, service.create_schedule(db, p, body))


@router.get("/schedules/resolve", response_model=list[s.ResolvedDayOut], tags=["schedules"])
def resolve_schedule(
    employee_id: int,
    date_from: date,
    date_to: date,
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> list[s.ResolvedDayOut]:
    """Schedule that applies to an employee on each day of a period (FR-PLN-08)."""
    if date_to < date_from or (date_to - date_from).days > 61:
        raise ApiError(422, "INVALID_PERIOD", "Give a period of at most 62 days")
    emp = get_visible(db, p, Employee, employee_id)
    plans = loader.PlanCache(db)
    ctx = loader.context_for(db, emp, date_from, date_to, plans)
    out: list[s.ResolvedDayOut] = []
    day = date_from
    while day <= date_to:
        rd = resolve(day, ctx)
        spec = rd.spec if rd else None
        out.append(
            s.ResolvedDayOut(
                day=day,
                kind=rd.kind if rd else "NO_SCHEDULE",
                source=rd.source if rd else None,
                schedule_id=rd.schedule_id if rd else None,
                schedule_name=plans.get(rd.schedule_id).name if rd and rd.schedule_id else None,
                expected_in=rd.expected_in if rd else None,
                expected_out=rd.expected_out if rd else None,
                target_minutes=rd.target_min if rd else 0,
                break_minutes=spec.break_minutes if spec and spec.working else 0,
                label=rd.label if rd else None,
            )
        )
        day += timedelta(days=1)
    return out


@router.get("/schedules/{schedule_id}", response_model=s.ScheduleOut, tags=["schedules"])
def get_schedule(
    schedule_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> s.ScheduleOut:
    return service.schedule_out(db, get_visible(db, p, Schedule, schedule_id))


@router.patch("/schedules/{schedule_id}", response_model=s.ScheduleOut, tags=["schedules"])
def update_schedule(
    schedule_id: int,
    body: s.ScheduleUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.ScheduleOut:
    return service.schedule_out(db, service.update_schedule(db, p, schedule_id, body))


@router.put("/schedules/{schedule_id}/days", response_model=s.ScheduleOut, tags=["schedules"])
def replace_schedule_days(
    schedule_id: int,
    days: list[s.ScheduleDayIn],
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.ScheduleOut:
    """Replaces the whole day grid, bumps the version and recalculates open past days."""
    return service.schedule_out(db, service.replace_days(db, p, schedule_id, days))


@router.patch(
    "/schedules/{schedule_id}/deactivate", response_model=s.ScheduleOut, tags=["schedules"]
)
def deactivate_schedule(
    schedule_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.ScheduleOut:
    return service.schedule_out(db, service.set_schedule_active(db, p, schedule_id, False))


@router.patch("/schedules/{schedule_id}/activate", response_model=s.ScheduleOut, tags=["schedules"])
def activate_schedule(
    schedule_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.ScheduleOut:
    return service.schedule_out(db, service.set_schedule_active(db, p, schedule_id, True))


# --- Schedule assignments -------------------------------------------------------


@router.get(
    "/schedule-assignments",
    response_model=Page[s.ScheduleAssignmentOut],
    tags=["schedule-assignments"],
)
def list_schedule_assignments(
    schedule_id: int | None = None,
    target_type: TargetType | None = None,
    target_id: int | None = None,
    on: date | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.ScheduleAssignmentOut]:
    stmt = repo.schedule_assignments(
        p, schedule_id=schedule_id, target_type=target_type, target_id=target_id, on=on
    )
    rows, total = paginate(db, stmt, pg)
    return Page(items=[service.assignment_out(db, r) for r in rows], total=total, **pg.model_dump())


@router.post(
    "/schedule-assignments",
    response_model=s.ScheduleAssignmentOut,
    status_code=status.HTTP_201_CREATED,
    tags=["schedule-assignments"],
)
def create_schedule_assignment(
    body: s.ScheduleAssignmentCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.ScheduleAssignmentOut:
    return service.create_assignment(db, p, body)


@router.patch(
    "/schedule-assignments/{assignment_id}",
    response_model=s.ScheduleAssignmentOut,
    tags=["schedule-assignments"],
)
def update_schedule_assignment(
    assignment_id: int,
    body: s.ScheduleAssignmentUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.ScheduleAssignmentOut:
    return service.update_assignment(db, p, assignment_id, body)


# --- Exceptions -----------------------------------------------------------------


@router.get(
    "/schedule-exceptions",
    response_model=Page[s.ScheduleExceptionOut],
    tags=["schedule-exceptions"],
)
def list_schedule_exceptions(
    employee_id: int | None = None,
    team_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    active: bool | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.ScheduleExceptionOut]:
    stmt = repo.exceptions(
        p,
        employee_id=employee_id,
        team_id=team_id,
        date_from=date_from,
        date_to=date_to,
        active=active,
    )
    rows, total = paginate(db, stmt, pg)
    return Page(
        items=[s.ScheduleExceptionOut.model_validate(r) for r in rows],
        total=total,
        **pg.model_dump(),
    )


@router.post(
    "/schedule-exceptions",
    response_model=s.ScheduleExceptionOut,
    status_code=status.HTTP_201_CREATED,
    tags=["schedule-exceptions"],
)
def create_schedule_exception(
    body: s.ScheduleExceptionCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> ScheduleException:
    return service.create_exception(db, p, body)


@router.get(
    "/schedule-exceptions/{exception_id}",
    response_model=s.ScheduleExceptionOut,
    tags=["schedule-exceptions"],
)
def get_schedule_exception(
    exception_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> ScheduleException:
    return get_visible(db, p, ScheduleException, exception_id)


@router.patch(
    "/schedule-exceptions/{exception_id}",
    response_model=s.ScheduleExceptionOut,
    tags=["schedule-exceptions"],
)
def update_schedule_exception(
    exception_id: int,
    body: s.ScheduleExceptionUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> ScheduleException:
    return service.update_exception(db, p, exception_id, body)


@router.patch(
    "/schedule-exceptions/{exception_id}/deactivate",
    response_model=s.ScheduleExceptionOut,
    tags=["schedule-exceptions"],
)
def deactivate_schedule_exception(
    exception_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> ScheduleException:
    return service.set_exception_active(db, p, exception_id, False)


@router.patch(
    "/schedule-exceptions/{exception_id}/activate",
    response_model=s.ScheduleExceptionOut,
    tags=["schedule-exceptions"],
)
def activate_schedule_exception(
    exception_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> ScheduleException:
    return service.set_exception_active(db, p, exception_id, True)


# --- Absences -------------------------------------------------------------------


@router.get("/absences", response_model=Page[s.AbsenceOut], tags=["absences"])
def list_absences(
    employee_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    absence_type: AbsenceType | None = None,
    active: bool | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.AbsenceOut]:
    stmt = repo.absences(
        p, employee_id=employee_id, date_from=date_from, date_to=date_to, active=active
    )
    if absence_type:
        stmt = stmt.where(Absence.absence_type == absence_type)
    rows, total = paginate(db, stmt, pg)
    return Page(
        items=[s.AbsenceOut.model_validate(r) for r in rows], total=total, **pg.model_dump()
    )


@router.post(
    "/absences", response_model=s.AbsenceOut, status_code=status.HTTP_201_CREATED, tags=["absences"]
)
def create_absence(
    body: s.AbsenceCreate, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> Absence:
    return service.create_absence(db, p, body)


@router.get("/absences/{absence_id}", response_model=s.AbsenceOut, tags=["absences"])
def get_absence(
    absence_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> Absence:
    return get_visible(db, p, Absence, absence_id)


@router.patch("/absences/{absence_id}", response_model=s.AbsenceOut, tags=["absences"])
def update_absence(
    absence_id: int,
    body: s.AbsenceUpdate,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> Absence:
    return service.update_absence(db, p, absence_id, body)


@router.patch("/absences/{absence_id}/deactivate", response_model=s.AbsenceOut, tags=["absences"])
def deactivate_absence(
    absence_id: int, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> Absence:
    return service.set_absence_active(db, p, absence_id, False)


@router.patch("/absences/{absence_id}/activate", response_model=s.AbsenceOut, tags=["absences"])
def activate_absence(
    absence_id: int, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> Absence:
    return service.set_absence_active(db, p, absence_id, True)


# --- Holidays -------------------------------------------------------------------


@router.get("/holidays", response_model=Page[s.HolidayOut], tags=["holidays"])
def list_holidays(
    company_id: int | None = None,
    year: int | None = None,
    active: bool | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.HolidayOut]:
    rows, total = paginate(
        db, repo.holidays(p, company_id=company_id, year=year, active=active), pg
    )
    return Page(
        items=[s.HolidayOut.model_validate(r) for r in rows], total=total, **pg.model_dump()
    )


@router.post(
    "/holidays", response_model=s.HolidayOut, status_code=status.HTTP_201_CREATED, tags=["holidays"]
)
def create_holiday(
    body: s.HolidayCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Holiday:
    return service.create_holiday(db, p, body)


@router.post("/holidays/copy-year", response_model=list[s.HolidayOut], tags=["holidays"])
def copy_holidays(
    body: s.HolidayCopy, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> list[Holiday]:
    """Copies a year's holidays; moving (religious) dates must then be confirmed."""
    return service.copy_holidays(db, p, body)


@router.patch("/holidays/{holiday_id}", response_model=s.HolidayOut, tags=["holidays"])
def update_holiday(
    holiday_id: int,
    body: s.HolidayUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> Holiday:
    return service.update_holiday(db, p, holiday_id, body)


@router.patch("/holidays/{holiday_id}/deactivate", response_model=s.HolidayOut, tags=["holidays"])
def deactivate_holiday(
    holiday_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Holiday:
    return service.set_holiday_active(db, p, holiday_id, False)


@router.patch("/holidays/{holiday_id}/activate", response_model=s.HolidayOut, tags=["holidays"])
def activate_holiday(
    holiday_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Holiday:
    return service.set_holiday_active(db, p, holiday_id, True)
