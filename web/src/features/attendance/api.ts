/** Typed calls to the attendance, anomaly and validation APIs (DE-API-06/07/08). */
import { api, unwrap, type Schemas } from "../../api/client";
import type { ReportFilters } from "../../components/reportFilters";
import { clean, type PageQuery } from "../org/api";

export type AttendanceDay = Schemas["AttendanceDayOut"];
type DayDetailOut = Schemas["AttendanceDayDetailOut"];
/** The day detail with its lists always present. */
export type DayDetail = DayDetailOut &
  Required<
    Pick<
      DayDetailOut,
      "anomalies" | "all_anomalies" | "punches" | "corrections" | "validations" | "audit"
    >
  >;
export type DayPunch = Schemas["DayPunchOut"];
export type Correction = Schemas["CorrectionOut"];
export type CorrectionIn = Schemas["CorrectionIn"];
export type CorrectionAction = CorrectionIn["action"];
export type DayStatus = AttendanceDay["status"];
export type PeriodLock = Schemas["PeriodLockOut"];

export const DAY_STATUSES: DayStatus[] = [
  "SCHEDULED",
  "PRESENT",
  "ABSENT",
  "EXCUSED",
  "OFF",
  "TO_REVIEW",
  "VALID",
  "PENDING_VALIDATION",
  "LOCKED",
];

export const keys = {
  days: ["attendance-days"] as const,
  day: (id: number) => ["attendance-days", id, "detail"] as const,
  periods: ["periods"] as const,
  corrections: ["corrections"] as const,
};

export const listAttendanceDays = (q: PageQuery & ReportFilters & { status?: DayStatus }) =>
  unwrap(api.GET("/api/v1/attendance-days", { params: { query: clean(q) } }));
export const recalculate = (body: Schemas["RecalculateIn"]) =>
  unwrap(api.POST("/api/v1/attendance/recalculate", { body }));
export function withLists(d: DayDetailOut): DayDetail {
  return {
    ...d,
    anomalies: d.anomalies ?? [],
    all_anomalies: d.all_anomalies ?? [],
    punches: d.punches ?? [],
    corrections: d.corrections ?? [],
    validations: d.validations ?? [],
    audit: d.audit ?? [],
  };
}

export const getDayDetail = (id: number) =>
  unwrap(
    api.GET("/api/v1/attendance-days/{day_id}/detail", { params: { path: { day_id: id } } }),
  ).then(withLists);

// --- Corrections (FR-ANO-03…05, FR-VAL-06) ---------------------------------------
export const createCorrection = (dayId: number, body: CorrectionIn) =>
  unwrap(
    api.POST("/api/v1/attendance-days/{day_id}/corrections", {
      params: { path: { day_id: dayId } },
      body,
    }),
  ).then(withLists);
export const revertCorrection = (id: number, reason: string) =>
  unwrap(
    api.POST("/api/v1/corrections/{correction_id}/revert", {
      params: { path: { correction_id: id } },
      body: { reason },
    }),
  );
export const confirmCorrection = (id: number) =>
  unwrap(
    api.POST("/api/v1/corrections/{correction_id}/confirm", {
      params: { path: { correction_id: id } },
    }),
  );
export const rejectCorrection = (id: number, reason: string) =>
  unwrap(
    api.POST("/api/v1/corrections/{correction_id}/reject", {
      params: { path: { correction_id: id } },
      body: { reason },
    }),
  );
export const listCorrections = (q: PageQuery & ReportFilters & { status?: Correction["status"] }) =>
  unwrap(api.GET("/api/v1/corrections", { params: { query: clean(q) } }));

// --- Period lock (FR-CAL-11) -----------------------------------------------------
export const listPeriods = (company_id?: number) =>
  unwrap(api.GET("/api/v1/periods", { params: { query: clean({ company_id }) } }));
export const lockPeriod = (month: string, body: Schemas["PeriodLockIn"]) =>
  unwrap(api.POST("/api/v1/periods/{month}/lock", { params: { path: { month } }, body }));
export const unlockPeriod = (month: string, body: Schemas["PeriodUnlockIn"]) =>
  unwrap(api.POST("/api/v1/periods/{month}/unlock", { params: { path: { month } }, body }));

// --- Employee history (FR-DSH-05) ------------------------------------------------
export const getHistory = (employeeId: number, date_from: string, date_to: string) =>
  unwrap(
    api.GET("/api/v1/employees/{employee_id}/history", {
      params: { path: { employee_id: employeeId }, query: { date_from, date_to } },
    }),
  );
