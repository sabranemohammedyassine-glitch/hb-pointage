import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { useLocation } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthContext, type AuthState } from "../auth/AuthProvider";
import { json, ME_HR, mockFetch, renderWithProviders } from "../test/utils";
import { ReportFilterBar } from "./ReportFilterBar";
import { monthOf, parseFilters, useReportFilters } from "./reportFilters";

const hr: AuthState = {
  me: ME_HR,
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  hasRole: (...roles) => roles.includes("HR"),
};
const page = (items: unknown[]) => () => json({ items, total: items.length, page: 1, size: 200 });

function Harness() {
  const [filters, setFilters] = useReportFilters({ date_from: "2026-05-01" });
  const location = useLocation();
  return (
    <>
      <ReportFilterBar value={filters} onChange={setFilters} />
      <output data-testid="search">{location.search}</output>
    </>
  );
}

describe("report filters (FR-DSH-02)", () => {
  it("parses the URL and computes a month", () => {
    const f = parseFilters(new URLSearchParams("site_id=3&department=RH&team_id=x"));
    expect(f).toEqual({ site_id: 3, department: "RH" });
    expect(monthOf("2026-02-10")).toEqual({ date_from: "2026-02-01", date_to: "2026-02-28" });
  });

  it("keeps the filters in the URL", async () => {
    mockFetch({
      "GET /api/v1/sites": page([
        { id: 2, name: "Siège Rabat" },
        { id: 3, name: "Unité Meknès" },
      ]),
      "GET /api/v1/teams": page([]),
      "GET /api/v1/employees": page([]),
    });
    renderWithProviders(
      <AuthContext.Provider value={hr}>
        <Harness />
      </AuthContext.Provider>,
      { route: "/attendance?site_id=2" },
    );
    const bar = screen.getByTestId("report-filters");
    expect(await within(bar).findByText("Siège Rabat")).toBeInTheDocument();

    fireEvent.mouseDown(within(bar).getAllByRole("combobox")[0] as HTMLElement);
    fireEvent.click(await screen.findByRole("option", { name: "Unité Meknès" }));
    await waitFor(() => expect(screen.getByTestId("search").textContent).toContain("site_id=3"));
    // The default period is written to the URL with the first change.
    expect(screen.getByTestId("search").textContent).toContain("date_from=2026-05-01");
  });
});
