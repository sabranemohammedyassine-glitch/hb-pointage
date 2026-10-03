import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";

/** Report filters shared by the dashboard, lists and exports (FR-DSH-02, FR-EXP-02). */
export interface ReportFilters {
  company_id?: number;
  site_id?: number;
  team_id?: number;
  department?: string;
  employee_id?: number;
  date_from?: string;
  date_to?: string;
}

const NUMBERS = ["company_id", "site_id", "team_id", "employee_id"] as const;
const STRINGS = ["department", "date_from", "date_to"] as const;
export const FILTER_KEYS = [...NUMBERS, ...STRINGS] as const;

export function parseFilters(params: URLSearchParams): ReportFilters {
  const out: ReportFilters = {};
  for (const key of NUMBERS) {
    const value = Number(params.get(key));
    if (params.get(key) && Number.isInteger(value)) out[key] = value;
  }
  for (const key of STRINGS) {
    const value = params.get(key);
    if (value) out[key] = value;
  }
  return out;
}

/**
 * Filters kept in the URL search params, so they survive navigation and can be shared.
 * `defaults` apply to the keys missing from the URL (e.g. the current month).
 */
export function useReportFilters(
  defaults: ReportFilters = {},
): [ReportFilters, (next: ReportFilters) => void] {
  const [params, setParams] = useSearchParams();
  const defaultsKey = JSON.stringify(defaults);
  const filters = useMemo(
    () => ({ ...(JSON.parse(defaultsKey) as ReportFilters), ...parseFilters(params) }),
    [params, defaultsKey],
  );
  const setFilters = useCallback(
    (next: ReportFilters) => {
      setParams(
        (prev) => {
          const out = new URLSearchParams(prev);
          for (const key of FILTER_KEYS) {
            const value = next[key];
            if (value === undefined || value === "") out.delete(key);
            else out.set(key, String(value));
          }
          return out;
        },
        { replace: true },
      );
    },
    [setParams],
  );
  return [filters, setFilters];
}

/** First and last day of the month containing `isoDate` (YYYY-MM-DD). */
export function monthOf(isoDate: string): { date_from: string; date_to: string } {
  const [y, m] = isoDate.split("-").map(Number) as [number, number];
  const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const mm = String(m).padStart(2, "0");
  return { date_from: `${y}-${mm}-01`, date_to: `${y}-${mm}-${String(last).padStart(2, "0")}` };
}
