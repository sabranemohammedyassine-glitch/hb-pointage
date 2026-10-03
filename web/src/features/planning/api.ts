/** Typed calls to the planning API (DE-API-03), shared by the planning screens. */
import { api, unwrap, type Schemas } from "../../api/client";
import { clean, type PageQuery } from "../org/api";

export type Schedule = Schemas["ScheduleOut"];
export type ScheduleType = Schedule["schedule_type"];
export type ScheduleDayIn = Schemas["ScheduleDayIn"];
export type ScheduleAssignment = Schemas["ScheduleAssignmentOut"];
export type TargetType = ScheduleAssignment["target_type"];
export type ScheduleException = Schemas["ScheduleExceptionOut"];
export type Absence = Schemas["AbsenceOut"];
export type AbsenceType = Absence["absence_type"];
export type Holiday = Schemas["HolidayOut"];
export type ResolvedDay = Schemas["ResolvedDayOut"];

export const SCHEDULE_TYPES: ScheduleType[] = [
  "FIXED",
  "VARIABLE",
  "SHIFT",
  "SITE_DEFAULT",
  "EXCEPTION",
];
export const TARGET_TYPES: TargetType[] = ["EMPLOYEE", "TEAM", "SITE"];
export const ABSENCE_TYPES: AbsenceType[] = ["LEAVE", "SICK", "MISSION", "TRAINING", "OTHER"];

export const keys = {
  schedules: ["schedules"] as const,
  schedule: (id: number) => ["schedules", id] as const,
  assignments: (scheduleId: number) => ["schedules", scheduleId, "assignments"] as const,
  resolve: ["schedules", "resolve"] as const,
  exceptions: ["schedule-exceptions"] as const,
  absences: ["absences"] as const,
  holidays: ["holidays"] as const,
};

// --- Schedules ------------------------------------------------------------------
export const listSchedules = (
  q: PageQuery & { active?: boolean; q?: string; schedule_type?: ScheduleType },
) => unwrap(api.GET("/api/v1/schedules", { params: { query: clean(q) } }));
export const allActiveSchedules = () =>
  listSchedules({ page: 1, size: 200, active: true }).then((p) => p.items);
export const getSchedule = (id: number) =>
  unwrap(api.GET("/api/v1/schedules/{schedule_id}", { params: { path: { schedule_id: id } } }));
export const createSchedule = (body: Schemas["ScheduleCreate"]) =>
  unwrap(api.POST("/api/v1/schedules", { body }));
export const updateSchedule = (id: number, body: Schemas["ScheduleUpdate"]) =>
  unwrap(
    api.PATCH("/api/v1/schedules/{schedule_id}", { params: { path: { schedule_id: id } }, body }),
  );
export const replaceScheduleDays = (id: number, body: ScheduleDayIn[]) =>
  unwrap(
    api.PUT("/api/v1/schedules/{schedule_id}/days", {
      params: { path: { schedule_id: id } },
      body,
    }),
  );
export const setScheduleActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/schedules/{schedule_id}/activate"
        : "/api/v1/schedules/{schedule_id}/deactivate",
      { params: { path: { schedule_id: id } } },
    ),
  );
export const resolveSchedule = (q: { employee_id: number; date_from: string; date_to: string }) =>
  unwrap(api.GET("/api/v1/schedules/resolve", { params: { query: q } }));

// --- Schedule assignments -------------------------------------------------------------
export const listScheduleAssignments = (
  q: PageQuery & { schedule_id?: number; target_type?: TargetType; target_id?: number },
) => unwrap(api.GET("/api/v1/schedule-assignments", { params: { query: clean(q) } }));
export const createScheduleAssignment = (body: Schemas["ScheduleAssignmentCreate"]) =>
  unwrap(api.POST("/api/v1/schedule-assignments", { body }));
export const endScheduleAssignment = (id: number, validTo: string) =>
  unwrap(
    api.PATCH("/api/v1/schedule-assignments/{assignment_id}", {
      params: { path: { assignment_id: id } },
      body: { valid_to: validTo },
    }),
  );

// --- Exceptions -------------------------------------------------------------------
export const listExceptions = (
  q: PageQuery & { employee_id?: number; date_from?: string; date_to?: string; active?: boolean },
) => unwrap(api.GET("/api/v1/schedule-exceptions", { params: { query: clean(q) } }));
export const createException = (body: Schemas["ScheduleExceptionCreate"]) =>
  unwrap(api.POST("/api/v1/schedule-exceptions", { body }));
export const setExceptionActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/schedule-exceptions/{exception_id}/activate"
        : "/api/v1/schedule-exceptions/{exception_id}/deactivate",
      { params: { path: { exception_id: id } } },
    ),
  );

// --- Absences -------------------------------------------------------------------
export const listAbsences = (
  q: PageQuery & { employee_id?: number; date_from?: string; date_to?: string; active?: boolean },
) => unwrap(api.GET("/api/v1/absences", { params: { query: clean(q) } }));
export const createAbsence = (body: Schemas["AbsenceCreate"]) =>
  unwrap(api.POST("/api/v1/absences", { body }));
export const setAbsenceActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/absences/{absence_id}/activate"
        : "/api/v1/absences/{absence_id}/deactivate",
      { params: { path: { absence_id: id } } },
    ),
  );

// --- Holidays -------------------------------------------------------------------
export const listHolidays = (q: PageQuery & { year?: number; active?: boolean }) =>
  unwrap(api.GET("/api/v1/holidays", { params: { query: clean(q) } }));
export const createHoliday = (body: Schemas["HolidayCreate"]) =>
  unwrap(api.POST("/api/v1/holidays", { body }));
export const updateHoliday = (id: number, body: Schemas["HolidayUpdate"]) =>
  unwrap(
    api.PATCH("/api/v1/holidays/{holiday_id}", { params: { path: { holiday_id: id } }, body }),
  );
export const setHolidayActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/holidays/{holiday_id}/activate"
        : "/api/v1/holidays/{holiday_id}/deactivate",
      { params: { path: { holiday_id: id } } },
    ),
  );
export const copyHolidays = (body: Schemas["HolidayCopy"]) =>
  unwrap(api.POST("/api/v1/holidays/copy-year", { body }));

/** "08:30:00" → "08:30" for time inputs and tables. */
export const hhmm = (t: string | null | undefined) => (t ? t.slice(0, 5) : "");

/** Minutes → "7h30". */
export function formatMinutes(m: number | null | undefined): string {
  if (m === null || m === undefined) return "";
  const sign = m < 0 ? "-" : "";
  const abs = Math.abs(m);
  return `${sign}${Math.floor(abs / 60)}h${String(abs % 60).padStart(2, "0")}`;
}

/** Local wall time ("08:42") of an instant, in the site time zone (DR-05). */
export function formatTime(iso: string | null | undefined, tz = "Africa/Casablanca"): string {
  if (!iso) return "";
  return new Intl.DateTimeFormat("fr-FR", {
    timeZone: tz,
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

/** ISO date shifted by `days` (calendar arithmetic, time-zone free). */
export function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
