import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { json, ME_HR, mockFetch, renderWithProviders } from "../test/utils";
import { AuthContext, AuthProvider, type AuthState, type Me } from "./AuthProvider";
import { LoginPage } from "./LoginPage";
import { RequireRole } from "./RequireRole";

afterEach(() => {
  vi.unstubAllGlobals();
});

const UNAUTHORIZED = () =>
  json(
    { type: "x", title: "Invalid refresh token", status: 401, code: "INVALID_REFRESH_TOKEN" },
    401,
  );

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireRole />}>
        <Route path="/" element={<p>Home page</p>} />
      </Route>
    </Routes>
  );
}

describe("login flow", () => {
  it("redirects to /login without a session, then signs in and returns home", async () => {
    const { calls } = mockFetch({
      "POST /api/v1/auth/refresh": UNAUTHORIZED,
      "POST /api/v1/auth/login": () =>
        json({ access_token: "tok", token_type: "bearer", expires_in: 900, me: ME_HR }),
    });
    renderWithProviders(
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>,
    );

    const user = userEvent.setup();
    await user.type(await screen.findByLabelText(/e-mail/i), "rh@hb.example");
    await user.type(screen.getByLabelText(/mot de passe/i), "ChangeMe123!");
    await user.click(screen.getByRole("button", { name: /se connecter/i }));

    expect(await screen.findByText("Home page")).toBeInTheDocument();
    const login = calls.find((c) => c.url.endsWith("/auth/login"));
    expect(await login?.json()).toEqual({ email: "rh@hb.example", password: "ChangeMe123!" });
  });

  it("shows the translated API error on bad credentials", async () => {
    mockFetch({
      "POST /api/v1/auth/refresh": UNAUTHORIZED,
      "POST /api/v1/auth/login": () =>
        json({ type: "x", title: "Invalid", status: 401, code: "INVALID_CREDENTIALS" }, 401),
    });
    renderWithProviders(
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>,
      { route: "/login" },
    );
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText(/e-mail/i), "rh@hb.example");
    await user.type(screen.getByLabelText(/mot de passe/i), "wrong");
    await user.click(screen.getByRole("button", { name: /se connecter/i }));
    expect(await screen.findByText("Identifiant ou mot de passe incorrect.")).toBeInTheDocument();
  });

  it("restores the session silently from the refresh cookie", async () => {
    mockFetch({
      "POST /api/v1/auth/refresh": () =>
        json({ access_token: "tok", token_type: "bearer", expires_in: 900, me: ME_HR }),
    });
    renderWithProviders(
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>,
    );
    expect(await screen.findByText("Home page")).toBeInTheDocument();
  });
});

function withAuth(me: Me | null, ui: React.ReactElement) {
  const value: AuthState = {
    me,
    loading: false,
    login: vi.fn(),
    logout: vi.fn(),
    hasRole: (...roles) => !!me && me.roles.some((r) => (roles as string[]).includes(r)),
  };
  return <AuthContext.Provider value={value}>{ui}</AuthContext.Provider>;
}

describe("RequireRole", () => {
  const routes = (
    <Routes>
      <Route path="/login" element={<p>Login page</p>} />
      <Route element={<RequireRole roles={["SUPER_ADMIN", "COMPANY_ADMIN"]} />}>
        <Route path="/users" element={<p>Users page</p>} />
      </Route>
    </Routes>
  );

  it("sends anonymous visitors to the login page", async () => {
    renderWithProviders(withAuth(null, routes), { route: "/users" });
    expect(await screen.findByText("Login page")).toBeInTheDocument();
  });

  it("blocks a role that is not allowed", async () => {
    renderWithProviders(withAuth(ME_HR, routes), { route: "/users" });
    expect(await screen.findByText("Accès refusé")).toBeInTheDocument();
    expect(screen.queryByText("Users page")).not.toBeInTheDocument();
  });

  it("lets an allowed role through", async () => {
    renderWithProviders(withAuth({ ...ME_HR, roles: ["COMPANY_ADMIN"] }, routes), {
      route: "/users",
    });
    await waitFor(() => expect(screen.getByText("Users page")).toBeInTheDocument());
  });
});
