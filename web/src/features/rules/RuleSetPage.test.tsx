import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AuthContext, type AuthState } from "../../auth/AuthProvider";
import { json, ME_HR, mockFetch, renderWithProviders } from "../../test/utils";
import { RuleSetPage } from "./RuleSetPage";

const admin: AuthState = {
  me: { ...ME_HR, roles: ["COMPANY_ADMIN"] },
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  hasRole: (...roles) => roles.includes("COMPANY_ADMIN"),
};

describe("RuleSetPage", () => {
  it("creates the default rule set when the company has none", async () => {
    const created = { id: 7, version: 1, current: true };
    const { calls } = mockFetch({
      "GET /api/v1/rule-sets": () => json({ items: [], total: 0, page: 1, size: 100 }),
      "POST /api/v1/rule-sets": () => json(created, 201),
    });
    renderWithProviders(
      <AuthContext.Provider value={admin}>
        <RuleSetPage />
      </AuthContext.Provider>,
    );
    fireEvent.click(await screen.findByRole("button", { name: /valeurs par défaut/ }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST");
    expect(await post?.json()).toEqual({});
  });
});
