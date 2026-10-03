"""Punch ingestion (DE-API-05, SDD §7.1).

One pipeline serves online punches and offline sync items:
idempotency → event time (BR-24) → assigned site on the event date (FR-PNT-05) →
geofence, accuracy and mock checks with the configured policies (FR-PNT-06/07/11,
SDD §9.6) → coherence against the previous punch (BR-20…23) → insert → inline
recalculation of the attendance day.

A refused punch is logged as a rejected attempt (FR-PNT-10) and returned as a 422
problem; a debounced duplicate is not stored and returns the punch it duplicates.
"""

import logging
from dataclasses import dataclass, fields
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db_errors import constraint_name
from app.core.deps import Principal
from app.core.errors import ApiError
from app.core.timeutil import local_date, utcnow
from app.engine.eventtime import SyncClock, estimate
from app.engine.geo import Fix, Geofence, GeoResult, check
from app.engine.ingest import coherence
from app.modules.attendance import service as attendance
from app.modules.attendance.loader import engine_punch
from app.modules.org.models import Company, Employee, Site
from app.modules.punch import repository as repo
from app.modules.punch.models import Punch, RejectedPunchAttempt
from app.modules.punch.schemas import (
    DaySummary,
    PunchIn,
    PunchOut,
    SiteRef,
    SyncIn,
    SyncItemOut,
    SyncOut,
)
from app.modules.rules.service import effective_rule_set

log = logging.getLogger(__name__)

REJECT_MESSAGES = {
    "NO_ASSIGNMENT": "Punch refused: no site assignment on this date",
    "OUT_OF_ZONE": "Punch refused: outside the site zone",
    "GPS_UNAVAILABLE": "Punch refused: no GPS position",
    "GPS_INACCURATE": "Punch refused: GPS position not accurate enough",
}


@dataclass(frozen=True)
class PunchPolicy:
    """Rule-set parameters used at ingest (defaults: the rule_set server defaults)."""

    gps_policy: str = "ACCEPT_WITH_ANOMALY"
    gps_max_accuracy_m: int = 100
    out_of_zone_policy: str = "ACCEPT_WITH_ANOMALY"
    duplicate_window_sec: int = 120
    max_shift_minutes: int = 960
    offline_max_age_h: int = 72
    clock_drift_threshold_sec: int = 300
    auto_exit_enabled: bool = True
    auto_exit_grace_min: int = 10
    auto_exit_confirmations: int = 3
    safety_close_policy: str = "PLANNED_END"


def policy_for(db: Session, company_id: int, at: datetime) -> PunchPolicy:
    row = effective_rule_set(db, company_id, at)
    if row is None:
        return PunchPolicy()
    return PunchPolicy(**{f.name: getattr(row, f.name) for f in fields(PunchPolicy)})


@dataclass(frozen=True)
class SiteMatch:
    site: Site
    geo: GeoResult


def choose_site(
    candidates: list[Site], fix: Fix | None, hint: int | None, max_accuracy_m: float | None = None
) -> SiteMatch:
    """FR-PNT-05: nearest assigned site whose zone contains the fix, else the nearest one.

    Without GPS the hinted site is used when it is assigned, else the first candidate
    (principal assignments come first).
    """
    matches = [
        SiteMatch(s, check(Geofence(s.lat, s.lng, s.radius_m), fix, max_accuracy_m))
        for s in candidates
    ]
    if fix is None:
        return next((m for m in matches if m.site.id == hint), matches[0])
    inside = [m for m in matches if m.geo.inside]
    pool = inside or matches
    return min(pool, key=lambda m: m.geo.distance_m or 0.0)


def _out(punch: Punch, site: Site | None, duplicate: bool) -> PunchOut:
    anomalies = punch.anomaly_code.split(",") if punch.anomaly_code else []
    return PunchOut(
        punch_id=punch.id,
        result="DUPLICATE" if duplicate else punch.status,
        duplicate=duplicate,
        type=punch.punch_type,
        source=punch.source,
        event_time=punch.event_time,
        offline=punch.offline,
        site=SiteRef(id=site.id, name=site.name) if site else None,
        distance_m=round(punch.distance_m, 1) if punch.distance_m is not None else None,
        anomalies=anomalies,
    )


def _replay(db: Session, existing: Punch, employee_id: int) -> PunchOut:
    """FR-PNT-09 / FR-SYN-03: resending the same client UUID returns the stored result."""
    if existing.employee_id != employee_id:
        raise ApiError(409, "CLIENT_UUID_CONFLICT", "client_uuid already used")
    site = db.get(Site, existing.site_id) if existing.site_id else None
    return _out(existing, site, duplicate=True)


def _reject(
    db: Session,
    principal: Principal,
    body: PunchIn,
    code: str,
    match: SiteMatch | None = None,
) -> ApiError:
    """Logs the refused attempt (FR-PNT-10), commits it, and returns the 422 to raise."""
    assert principal.employee_id is not None
    db.add(
        RejectedPunchAttempt(
            employee_id=principal.employee_id,
            client_uuid=body.client_uuid,
            punch_type=body.type,
            site_id=match.site.id if match else None,
            device_id=principal.device_id,
            device_time=body.device_time,
            lat=body.lat,
            lng=body.lng,
            accuracy_m=body.accuracy_m,
            distance_m=match.geo.distance_m if match else None,
            mock_location=body.mock_location,
            reason=code,
        )
    )
    db.commit()
    return ApiError(
        422,
        code,
        REJECT_MESSAGES[code],
        type_=f"punch/{code.lower().replace('_', '-')}",
        extra={"result": "REJECTED"},
    )


def _sync_clock(body: PunchIn, sync: SyncClock | None) -> SyncClock | None:
    """An online automatic exit is placed at its first out-of-zone fix (SDD §9.4)."""
    meta = body.auto_exit_meta
    if sync is None and meta is not None and meta.sent_at_mono_ms is not None:
        return SyncClock(meta.sent_at_mono_ms, body.boot_count)
    return sync


def _geo_flags(
    db: Session, principal: Principal, body: PunchIn, match: SiteMatch, policy: PunchPolicy
) -> list[str]:
    """Applies the GPS and out-of-zone policies (SDD §9.6). An OUT is never refused:
    the employee may already have left the site (FR-PNT-08)."""
    status = match.geo.status
    refusable = body.type == "IN"
    if status in ("GPS_UNAVAILABLE", "GPS_INACCURATE"):
        if refusable and policy.gps_policy == "REFUSE":
            raise _reject(db, principal, body, status, match)
        return [status]
    if status == "OUT_OF_ZONE":
        if body.source == "AUTO_GEOFENCE":
            return []  # leaving the zone is the point of an automatic exit
        zone_policy = match.site.out_of_zone_policy or policy.out_of_zone_policy
        if refusable and zone_policy == "BLOCK":
            raise _reject(db, principal, body, status, match)
        return [status]
    return []


def ingest(
    db: Session,
    principal: Principal,
    body: PunchIn,
    *,
    received_at: datetime | None = None,
    sync: SyncClock | None = None,
) -> tuple[PunchOut, bool]:
    """Stores one punch and recalculates its day. Returns (result, created).

    `sync` is set for items of an offline batch (FR-SYN-04). Commits.
    """
    assert principal.employee_id is not None
    existing = repo.by_client_uuid(db, body.client_uuid)
    if existing is not None:
        return _replay(db, existing, principal.employee_id), False

    employee = db.get(Employee, principal.employee_id)
    company = db.get(Company, principal.company_id)
    assert employee is not None and company is not None
    received_at = received_at or utcnow()
    offline = sync is not None
    policy = policy_for(db, company.id, received_at)
    et = estimate(
        received_at,
        body.device_time,
        body.mono_ms,
        body.boot_count,
        _sync_clock(body, sync),
        policy.clock_drift_threshold_sec,
        policy.offline_max_age_h,
    )
    event_time = et.at
    if offline:
        policy = policy_for(db, company.id, event_time)

    event_date = local_date(event_time, company.timezone)
    candidates = [site for site, _ in repo.assigned_sites(db, employee.id, event_date)]
    if not candidates:
        raise _reject(db, principal, body, "NO_ASSIGNMENT")
    fix = (
        Fix(body.lat, body.lng, body.accuracy_m)
        if body.lat is not None and body.lng is not None
        else None
    )
    match = choose_site(candidates, fix, body.site_id_hint, policy.gps_max_accuracy_m)
    flags = _geo_flags(db, principal, body, match, policy)
    if body.mock_location:
        flags.append("MOCK_LOCATION")
    flags += et.flags
    if body.source == "AUTO_GEOFENCE" and (
        offline or body.auto_exit_meta is None or not body.auto_exit_meta.certain
    ):
        flags.append("AUTO_EXIT_UNCERTAIN")  # FR-EXT-08

    previous = repo.last_punch_at_or_before(db, employee.id, event_time)
    verdict = coherence(
        engine_punch(previous) if previous else None,
        body.type,
        event_time,
        policy.duplicate_window_sec,
        policy.max_shift_minutes,
    )
    if verdict.kind == "DUPLICATE":
        assert previous is not None
        return _replay(db, previous, employee.id), False
    flags += verdict.flags

    punch = Punch(
        client_uuid=body.client_uuid,
        employee_id=employee.id,
        site_id=match.site.id,
        device_id=principal.device_id,
        punch_type=body.type,
        source=body.source,
        server_received_at=received_at,
        device_time=body.device_time,
        event_time=event_time,
        mono_ms=body.mono_ms,
        boot_count=body.boot_count,
        lat=body.lat,
        lng=body.lng,
        accuracy_m=body.accuracy_m,
        distance_m=match.geo.distance_m,
        status="ACCEPTED_WITH_ANOMALY" if flags else "ACCEPTED",
        anomaly_code=",".join(dict.fromkeys(flags)) or None,
        offline=offline,
        mock_location=body.mock_location,
        auto_exit_meta=body.auto_exit_meta.model_dump() if body.auto_exit_meta else None,
    )
    db.add(punch)
    try:
        db.commit()
    except IntegrityError as exc:
        # Two concurrent retries of the same punch: the loser returns the winner's result.
        db.rollback()
        if constraint_name(exc) != "uq_punch_client_uuid":
            raise
        existing = repo.by_client_uuid(db, body.client_uuid)
        assert existing is not None
        return _replay(db, existing, employee.id), False
    out = _out(punch, match.site, duplicate=False)
    out.day = recalculate(db, punch, company.timezone)
    return out, True


def sync_batch(db: Session, principal: Principal, body: SyncIn) -> SyncOut:
    """FR-SYN-02…05: every item gets its own result; one refusal never blocks the rest."""
    received_at = utcnow()
    clock = SyncClock(body.sync_mono_ms, body.sync_boot_count, body.sync_device_time)
    results: list[SyncItemOut] = []
    for item in body.items:
        try:
            out, _ = ingest(db, principal, item, received_at=received_at, sync=clock)
        except ApiError as err:
            db.rollback()
            results.append(
                SyncItemOut(
                    client_uuid=item.client_uuid,
                    result="REJECTED",
                    error_code=err.code,
                    error=err.title,
                )
            )
            continue
        results.append(SyncItemOut(client_uuid=item.client_uuid, result=out.result, punch=out))
    return SyncOut(items=results)


def recalculate(db: Session, punch: Punch, tz: str) -> DaySummary | None:
    """Recalculates the punch's attendance day (the local date, or the day before for a
    night shift). The punch is already committed: a failure here only delays the day,
    which the queue will pick up."""
    local = local_date(punch.event_time, tz)
    try:
        done = attendance.recompute_now(db, punch.employee_id, [local - timedelta(days=1), local])
        db.commit()
    except Exception:
        db.rollback()
        log.exception("attendance recalculation failed after punch %s", punch.id)
        return None
    for work_date, computed in done.items():
        if punch.id in computed.punch_ids and computed.day is not None:
            day = computed.day
            return DaySummary(
                work_date=work_date,
                status=day.status,
                expected_in=day.expected_in,
                expected_out=day.expected_out,
            )
    return None
