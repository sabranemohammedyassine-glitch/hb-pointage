import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AuthContext, type AuthState } from "../../auth/AuthProvider";
import { json, ME_HR, mockFetch, renderWithProviders } from "../../test/utils";
import { DashboardPage } from "./DashboardPage";

const hr: AuthState = {
  me: ME_HR,
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  hasRole: (...roles) => roles.includes("HR"),
};
const page = () => json({ items: [], total: 0, page: 1, size: 200 });

describe("DashboardPage (FR-DSH-01…04)", () => {
  it("shows today's tiles, the anomaly days and the period totals", async () => {
    const { calls } = mockFetch({
      "GET /api/v1/sites": page,
      "GET /api/v1/teams": page,
      "GET /api/v1/employees": page,
      "GET /api/v1/dashboard/today": () =>
        json({
          date: "2026-05-12",
          generated_at: "2026-05-12T09:00:00Z",
          counts: {
            expected: 10,
            present: 6,
            exited: 1,
            absent: 1,
            not_arrived: 1,
            late: 2,
            anomaly: 3,
            excused: 1,
          },
          anomaly_days: [
            {
              day: {
                id: 42,
                work_date: "2026-05-11",
                matricule: "EMP-009",
                employee_name: "Idrissi Youssef",
              },
              open_count: 1,
              blocking_count: 1,
              codes: ["MISSING_OUT"],
            },
          ],
        }),
      "GET /api/v1/dashboard/totals": () =>
        json({
          date_from: "2026-05-01",
          date_to: "2026-05-31",
          totals: {
            normal_min: 9000,
            ot_candidate_min: 180,
            ot_retained_min: 120,
            ot_pending_min: 60,
            late_retained_min: 25,
            early_retained_min: 0,
            absent_days: 1,
            open_anomalies: 3,
            ot_candidate_by_category: { WORKDAY_DAY: 180 },
            ot_retained_by_category: { WORKDAY_DAY: 120 },
          },
          categories: [
            { code: "WORKDAY_DAY", label: "HS jour ouvrable (jour)", premium_pct: "25.00" },
          ],
          series: [],
        }),
    });
    renderWithProviders(
      <AuthContext.Provider value={hr}>
        <DashboardPage />
      </AuthContext.Provider>,
      { route: "/?date_from=2026-05-01&date_to=2026-05-31" },
    );
    await waitFor(() => expect(screen.getByTestId("tile-present")).toHaveTextContent("6"));
    expect(screen.getByTestId("tile-anomaly")).toHaveTextContent("3");
    expect(screen.getByText(/EMP-009 — Idrissi Youssef/)).toBeInTheDocument();
    expect(screen.getByText("Sortie manquante")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("total-otRetained")).toHaveTextContent("2h00"));
    expect(screen.getByText("+25 %")).toBeInTheDocument();
    // Today's tiles ignore the period filter.
    const today = calls.find((c) => c.url.includes("/dashboard/today"));
    expect(today?.url).not.toContain("date_from");
  });
});
