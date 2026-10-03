/** Typed calls to the org API (DE-API-02), shared by the org screens. */
import { api, unwrap, type Schemas } from "../../api/client";

export type Company = Schemas["CompanyOut"];
export type Site = Schemas["SiteOut"];
export type Employee = Schemas["EmployeeOut"];
export type Assignment = Schemas["AssignmentOut"];
export type Team = Schemas["TeamOut"];
export type Member = Schemas["MemberOut"];
export type User = Schemas["UserOut"];
export type Scope = Schemas["ScopeOut"];

export interface PageQuery {
  page: number;
  size: number;
}

/** Omits empty filter values so they are not sent as `?q=`. */
export function clean<T extends object>(q: T): T {
  return Object.fromEntries(
    Object.entries(q).filter(([, v]) => v !== "" && v !== undefined && v !== null),
  ) as T;
}

export const keys = {
  companies: ["companies"] as const,
  sites: ["sites"] as const,
  employees: ["employees"] as const,
  employee: (id: number) => ["employees", id] as const,
  assignments: (id: number) => ["employees", id, "assignments"] as const,
  teams: ["teams"] as const,
  team: (id: number) => ["teams", id] as const,
  members: (id: number) => ["teams", id, "members"] as const,
  users: ["users"] as const,
  scopes: (id: number) => ["users", id, "scopes"] as const,
};

// --- Companies ----------------------------------------------------------------
export const listCompanies = (q: PageQuery & { active?: boolean; q?: string }) =>
  unwrap(api.GET("/api/v1/companies", { params: { query: clean(q) } }));
export const createCompany = (body: Schemas["CompanyCreate"]) =>
  unwrap(api.POST("/api/v1/companies", { body }));
export const updateCompany = (id: number, body: Schemas["CompanyUpdate"]) =>
  unwrap(
    api.PATCH("/api/v1/companies/{company_id}", { params: { path: { company_id: id } }, body }),
  );
export const setCompanyActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/companies/{company_id}/activate"
        : "/api/v1/companies/{company_id}/deactivate",
      { params: { path: { company_id: id } } },
    ),
  );

// --- Sites --------------------------------------------------------------------
export const listSites = (q: PageQuery & { active?: boolean; q?: string; company_id?: number }) =>
  unwrap(api.GET("/api/v1/sites", { params: { query: clean(q) } }));
export const createSite = (body: Schemas["SiteCreate"]) =>
  unwrap(api.POST("/api/v1/sites", { body }));
export const updateSite = (id: number, body: Schemas["SiteUpdate"]) =>
  unwrap(api.PATCH("/api/v1/sites/{site_id}", { params: { path: { site_id: id } }, body }));
export const setSiteActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(active ? "/api/v1/sites/{site_id}/activate" : "/api/v1/sites/{site_id}/deactivate", {
      params: { path: { site_id: id } },
    }),
  );

// --- Employees ----------------------------------------------------------------
export const listEmployees = (
  q: PageQuery & {
    active?: boolean;
    q?: string;
    site_id?: number;
    team_id?: number;
    company_id?: number;
  },
) => unwrap(api.GET("/api/v1/employees", { params: { query: clean(q) } }));
export const getEmployee = (id: number) =>
  unwrap(api.GET("/api/v1/employees/{employee_id}", { params: { path: { employee_id: id } } }));
export const createEmployee = (body: Schemas["EmployeeCreate"]) =>
  unwrap(api.POST("/api/v1/employees", { body }));
export const updateEmployee = (id: number, body: Schemas["EmployeeUpdate"]) =>
  unwrap(
    api.PATCH("/api/v1/employees/{employee_id}", { params: { path: { employee_id: id } }, body }),
  );
export const setEmployeeActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(
      active
        ? "/api/v1/employees/{employee_id}/activate"
        : "/api/v1/employees/{employee_id}/deactivate",
      { params: { path: { employee_id: id } } },
    ),
  );
export const resetCredentials = (id: number, body: Schemas["CredentialsResetIn"]) =>
  unwrap(
    api.POST("/api/v1/employees/{employee_id}/reset-credentials", {
      params: { path: { employee_id: id } },
      body,
    }),
  );
export const listAssignments = (id: number) =>
  unwrap(
    api.GET("/api/v1/employees/{employee_id}/assignments", {
      params: { path: { employee_id: id } },
    }),
  );
export const createAssignment = (id: number, body: Schemas["AssignmentCreate"]) =>
  unwrap(
    api.POST("/api/v1/employees/{employee_id}/assignments", {
      params: { path: { employee_id: id } },
      body,
    }),
  );
export const endAssignment = (employeeId: number, assignmentId: number, validTo: string) =>
  unwrap(
    api.PATCH("/api/v1/employees/{employee_id}/assignments/{assignment_id}", {
      params: { path: { employee_id: employeeId, assignment_id: assignmentId } },
      body: { valid_to: validTo },
    }),
  );

// --- Teams --------------------------------------------------------------------
export const listTeams = (
  q: PageQuery & { active?: boolean; site_id?: number; company_id?: number },
) => unwrap(api.GET("/api/v1/teams", { params: { query: clean(q) } }));
export const getTeam = (id: number) =>
  unwrap(api.GET("/api/v1/teams/{team_id}", { params: { path: { team_id: id } } }));
export const createTeam = (body: Schemas["TeamCreate"]) =>
  unwrap(api.POST("/api/v1/teams", { body }));
export const updateTeam = (id: number, body: Schemas["TeamUpdate"]) =>
  unwrap(api.PATCH("/api/v1/teams/{team_id}", { params: { path: { team_id: id } }, body }));
export const setTeamActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(active ? "/api/v1/teams/{team_id}/activate" : "/api/v1/teams/{team_id}/deactivate", {
      params: { path: { team_id: id } },
    }),
  );
export const listMembers = (id: number) =>
  unwrap(api.GET("/api/v1/teams/{team_id}/members", { params: { path: { team_id: id } } }));
export const addMember = (id: number, body: Schemas["MemberCreate"]) =>
  unwrap(api.POST("/api/v1/teams/{team_id}/members", { params: { path: { team_id: id } }, body }));
export const endMember = (teamId: number, memberId: number, validTo: string) =>
  unwrap(
    api.PATCH("/api/v1/teams/{team_id}/members/{member_id}", {
      params: { path: { team_id: teamId, member_id: memberId } },
      body: { valid_to: validTo },
    }),
  );

// --- Users --------------------------------------------------------------------
export const listUsers = (q: PageQuery & { active?: boolean; q?: string }) =>
  unwrap(api.GET("/api/v1/users", { params: { query: clean(q) } }));
export const createUser = (body: Schemas["UserCreate"]) =>
  unwrap(api.POST("/api/v1/users", { body }));
export const updateUser = (id: number, body: Schemas["UserUpdate"]) =>
  unwrap(api.PATCH("/api/v1/users/{user_id}", { params: { path: { user_id: id } }, body }));
export const setUserActive = (id: number, active: boolean) =>
  unwrap(
    api.PATCH(active ? "/api/v1/users/{user_id}/activate" : "/api/v1/users/{user_id}/deactivate", {
      params: { path: { user_id: id } },
    }),
  );
export const listScopes = (id: number) =>
  unwrap(api.GET("/api/v1/users/{user_id}/scopes", { params: { path: { user_id: id } } }));
export const replaceScopes = (id: number, items: Schemas["ScopeItem"][]) =>
  unwrap(
    api.PUT("/api/v1/users/{user_id}/scopes", {
      params: { path: { user_id: id } },
      body: { items },
    }),
  );

/** Options for selects: up to 200 active items (enough for the prototype's scale). */
export const allActiveSites = (company_id?: number) =>
  listSites({ page: 1, size: 200, active: true, company_id }).then((p) => p.items);
export const allActiveTeams = (company_id?: number) =>
  listTeams({ page: 1, size: 200, active: true, company_id }).then((p) => p.items);
export const allActiveEmployees = (company_id?: number) =>
  listEmployees({ page: 1, size: 200, active: true, company_id }).then((p) => p.items);
export const allActiveCompanies = () =>
  listCompanies({ page: 1, size: 200, active: true }).then((p) => p.items);

/** Today's date as YYYY-MM-DD in the browser's local time zone. */
export function todayIso(): string {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}
