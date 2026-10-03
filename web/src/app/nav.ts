import type { Role } from "../auth/AuthProvider";

export interface NavItem {
  path: string;
  labelKey: string;
  /** Roles that see the entry; the same list guards the route (SRS §10.1). */
  roles: Role[];
}

const STAFF: Role[] = ["SUPER_ADMIN", "COMPANY_ADMIN", "HR", "MANAGER"];
const ADMINS: Role[] = ["SUPER_ADMIN", "COMPANY_ADMIN"];

// Daily work first (dashboard, anomalies, validation), then set-up screens.
export const NAV: NavItem[] = [
  { path: "/", labelKey: "nav.dashboard", roles: STAFF },
  { path: "/anomalies", labelKey: "nav.anomalies", roles: STAFF },
  { path: "/validation", labelKey: "nav.validation", roles: STAFF },
  { path: "/attendance", labelKey: "nav.attendance", roles: STAFF },
  { path: "/punches", labelKey: "nav.punches", roles: STAFF },
  { path: "/exports", labelKey: "nav.exports", roles: STAFF },
  { path: "/companies", labelKey: "nav.companies", roles: ADMINS },
  { path: "/sites", labelKey: "nav.sites", roles: STAFF },
  { path: "/employees", labelKey: "nav.employees", roles: STAFF },
  { path: "/teams", labelKey: "nav.teams", roles: STAFF },
  { path: "/users", labelKey: "nav.users", roles: ADMINS },
  { path: "/schedules", labelKey: "nav.schedules", roles: STAFF },
  { path: "/absences", labelKey: "nav.absences", roles: STAFF },
  { path: "/holidays", labelKey: "nav.holidays", roles: STAFF },
  { path: "/rules", labelKey: "nav.rules", roles: STAFF },
];

export const rolesFor = (path: string): Role[] => NAV.find((n) => n.path === path)?.roles ?? STAFF;
