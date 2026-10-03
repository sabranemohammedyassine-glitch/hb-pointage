/** Overtime validation (DE-API-08, FR-VAL-01…07). */
import { api, unwrap, type Schemas } from "../../api/client";
import type { ReportFilters } from "../../components/reportFilters";
import { clean, type PageQuery } from "../org/api";

export type ValidationRow = Schemas["ValidationRow"];
export type Decision = Schemas["OtDecisionIn"]["decision"];

export const keys = { pending: ["ot-validations"] as const };

export const listPending = (q: PageQuery & ReportFilters & { level?: 1 | 2 }) =>
  unwrap(api.GET("/api/v1/ot-validations/pending", { params: { query: clean(q) } }));
export const decide = (dayId: number, body: Schemas["OtDecisionIn"]) =>
  unwrap(
    api.POST("/api/v1/attendance-days/{day_id}/ot-validations", {
      params: { path: { day_id: dayId } },
      body,
    }),
  );

export interface DecisionForm {
  decision: Decision;
  minutes: string;
  comment: string;
}

/**
 * Client-side checks mirroring the API (FR-VAL-02/03): minutes between 0 and the
 * candidate to adjust; a comment to adjust, to reject, or to override the manager.
 */
export function decisionErrors(
  form: DecisionForm,
  candidate: number,
  override = false,
): Partial<Record<"minutes" | "comment", string>> {
  const errors: Partial<Record<"minutes" | "comment", string>> = {};
  if (form.decision === "ADJUST") {
    const m = Number(form.minutes);
    if (form.minutes.trim() === "" || !Number.isInteger(m) || m < 0) {
      errors.minutes = "validation.errors.minutes";
    } else if (m > candidate) {
      errors.minutes = "validation.errors.aboveCandidate";
    }
  }
  if ((form.decision !== "APPROVE" || override) && !form.comment.trim()) {
    errors.comment = "validation.errors.comment";
  }
  return errors;
}
