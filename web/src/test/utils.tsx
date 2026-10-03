import { CssBaseline, ThemeProvider } from "@mui/material";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import { theme } from "../app/theme";
import { NotifierProvider } from "../components/Notifier";

/** Renders `ui` with the app providers (without AuthProvider unless the test adds it). */
export function renderWithProviders(ui: React.ReactElement, { route = "/" } = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <NotifierProvider>
          <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
        </NotifierProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

type Handler = (req: Request) => Response | Promise<Response>;

/** Routes fetch calls by "METHOD /path" to handlers; unknown calls fail the test loudly. */
export function mockFetch(routes: Record<string, Handler>) {
  const calls: Request[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = new Request(input, init);
    calls.push(req.clone());
    const key = `${req.method} ${new URL(req.url).pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected fetch: ${key}`);
    return handler(req);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, calls };
}

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": status >= 400 ? "application/problem+json" : "application/json",
    },
  });

export const ME_HR = {
  kind: "user" as const,
  id: 3,
  full_name: "Khadija Zahraoui",
  email: "rh@hb.example",
  company_id: 1,
  roles: ["HR"],
  employee_id: null,
};
