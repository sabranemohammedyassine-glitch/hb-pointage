/** Raw punches and rejected attempts (DE-WEB-06, FR-DSH-06, FR-PNT-10). */
import { api, unwrap, type Schemas } from "../../api/client";
import { clean, type PageQuery } from "../org/api";

export type PunchRow = Schemas["PunchRow"];
export type RejectedRow = Schemas["RejectedRow"];

export const keys = { punches: ["punches"] as const, rejected: ["punches", "rejected"] as const };

export interface PunchQuery {
  employee_id?: number;
  site_id?: number;
  source?: string;
  anomalies_only?: boolean;
  mock_only?: boolean;
  offline_only?: boolean;
  date_from?: string;
  date_to?: string;
}

export const listPunches = (q: PageQuery & PunchQuery) =>
  unwrap(api.GET("/api/v1/punches", { params: { query: clean(q) } }));
export const listRejected = (
  q: PageQuery & { employee_id?: number; date_from?: string; date_to?: string },
) => unwrap(api.GET("/api/v1/punches/rejected", { params: { query: clean(q) } }));

/** Local calendar day → [start, end) instants for the datetime filters. */
export function dayRange(from?: string, to?: string): { date_from?: string; date_to?: string } {
  const next = (d: string) => {
    const x = new Date(`${d}T00:00:00`);
    x.setDate(x.getDate() + 1);
    return x.toISOString();
  };
  return {
    date_from: from ? new Date(`${from}T00:00:00`).toISOString() : undefined,
    date_to: to ? next(to) : undefined,
  };
}
