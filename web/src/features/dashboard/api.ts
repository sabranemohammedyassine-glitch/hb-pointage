/** Dashboard (DE-API-09, FR-DSH-01…04). */
import { api, unwrap, type Schemas } from "../../api/client";
import type { ReportFilters } from "../../components/reportFilters";
import { clean } from "../org/api";

export type Today = Schemas["DashboardTodayOut"];
export type Totals = Schemas["DashboardTotalsOut"];

export const keys = {
  today: ["dashboard", "today"] as const,
  totals: ["dashboard", "totals"] as const,
};

export const getToday = (f: ReportFilters) =>
  unwrap(api.GET("/api/v1/dashboard/today", { params: { query: clean(f) } }));
export const getTotals = (f: ReportFilters) =>
  unwrap(api.GET("/api/v1/dashboard/totals", { params: { query: clean(f) } }));
