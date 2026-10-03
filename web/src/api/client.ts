import createClient, { type Middleware } from "openapi-fetch";

import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

/** RFC 7807 error returned by the API (SDD §6.1). */
export interface Problem {
  type: string;
  title: string;
  status: number;
  code: string;
  detail?: unknown;
  errors?: { loc: (string | number)[]; msg: string }[];
}

export class ApiError extends Error {
  constructor(public readonly problem: Problem) {
    super(problem.title);
  }
  get code() {
    return this.problem.code;
  }
}

/**
 * Access token lives in memory only (DE-WEB-01); the refresh token is an httpOnly
 * cookie scoped to /api/v1/auth. AuthProvider wires these hooks.
 */
let accessToken: string | null = null;
let refreshHandler: (() => Promise<string | null>) | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function setRefreshHandler(handler: (() => Promise<string | null>) | null) {
  refreshHandler = handler;
}

const authMiddleware: Middleware = {
  onRequest({ request }) {
    if (accessToken) request.headers.set("Authorization", `Bearer ${accessToken}`);
    return request;
  },
};

// Retries a request once after a silent refresh when the access token has expired.
const retryFetch: typeof fetch = async (input, init) => {
  const request = new Request(input, init);
  const retry = request.clone();
  const response = await fetch(request);
  if (response.status !== 401 || !refreshHandler || retry.url.includes("/auth/")) {
    return response;
  }
  const token = await refreshHandler();
  if (!token) return response;
  retry.headers.set("Authorization", `Bearer ${token}`);
  return fetch(retry);
};

// Same origin as the SPA: Vite proxies /api in dev, the reverse proxy does in production.
export const api = createClient<paths>({ baseUrl: window.location.origin, fetch: retryFetch });
api.use(authMiddleware);

/** Unwraps an openapi-fetch result, throwing ApiError on failure. */
export async function unwrap<T>(
  promise: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await promise;
  if (error !== undefined || !response.ok) {
    const problem = (error as Problem | undefined) ?? {
      type: "network",
      title: response.statusText || "Erreur réseau",
      status: response.status,
      code: "HTTP_ERROR",
    };
    throw new ApiError(problem);
  }
  return data as T;
}
