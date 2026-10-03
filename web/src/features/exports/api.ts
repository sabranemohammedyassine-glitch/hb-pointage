/** Report downloads (DE-API-09, FR-EXP-01…04). */
import { api, ApiError, type Problem } from "../../api/client";
import type { ReportFilters } from "../../components/reportFilters";
import { clean } from "../org/api";

export type ReportKind = "daily" | "monthly";
export type ExportFormat = "pdf" | "xlsx" | "csv";

/** Downloads a report with the in-memory token (a plain link cannot carry it). */
export async function downloadReport(
  report: ReportKind,
  format: ExportFormat,
  filters: ReportFilters,
): Promise<{ blob: Blob; filename: string }> {
  const { data, error, response } = await api.GET("/api/v1/exports/{report}", {
    params: { path: { report }, query: clean({ format, ...filters }) },
    parseAs: "blob",
  });
  if (error !== undefined || !response.ok || !data) {
    let problem: Problem = {
      type: "http",
      title: response.statusText,
      status: response.status,
      code: "HTTP_ERROR",
    };
    try {
      problem = JSON.parse(await (error as Blob).text()) as Problem;
    } catch {
      // keep the generic problem
    }
    throw new ApiError(problem);
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `rapport.${format}`;
  return { blob: data as Blob, filename };
}

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
