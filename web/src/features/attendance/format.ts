import type { AttendanceDay } from "./api";

export const STATUS_COLORS: Partial<
  Record<AttendanceDay["status"], "success" | "warning" | "error" | "info">
> = {
  VALID: "success",
  PENDING_VALIDATION: "warning",
  TO_REVIEW: "error",
  ABSENT: "error",
  PRESENT: "info",
  EXCUSED: "info",
};
