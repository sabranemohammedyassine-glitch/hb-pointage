import { Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { Route, Routes } from "react-router-dom";

import { LoginPage } from "../auth/LoginPage";
import { RequireRole } from "../auth/RequireRole";
import { AnomaliesPage } from "../features/anomalies/AnomaliesPage";
import { AttendanceDaysPage } from "../features/attendance/AttendanceDaysPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { ExportsPage } from "../features/exports/ExportsPage";
import { CompaniesPage } from "../features/org/CompaniesPage";
import { EmployeeDetailPage } from "../features/org/EmployeeDetailPage";
import { EmployeesPage } from "../features/org/EmployeesPage";
import { SitesPage } from "../features/org/SitesPage";
import { TeamDetailPage } from "../features/org/TeamDetailPage";
import { TeamsPage } from "../features/org/TeamsPage";
import { UsersPage } from "../features/org/UsersPage";
import { AbsencesPage } from "../features/planning/AbsencesPage";
import { PunchesPage } from "../features/punches/PunchesPage";
import { HolidaysPage } from "../features/planning/HolidaysPage";
import { ScheduleDetailPage } from "../features/planning/ScheduleDetailPage";
import { SchedulesPage } from "../features/planning/SchedulesPage";
import { RuleSetPage } from "../features/rules/RuleSetPage";
import { ValidationPage } from "../features/validation/ValidationPage";
import { Layout } from "./Layout";
import { rolesFor } from "./nav";

function NotFound() {
  const { t } = useTranslation();
  return <Typography variant="h5">{t("errors.notFound")}</Typography>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireRole />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route element={<RequireRole roles={rolesFor("/anomalies")} />}>
            <Route path="anomalies" element={<AnomaliesPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/validation")} />}>
            <Route path="validation" element={<ValidationPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/punches")} />}>
            <Route path="punches" element={<PunchesPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/exports")} />}>
            <Route path="exports" element={<ExportsPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/companies")} />}>
            <Route path="companies" element={<CompaniesPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/sites")} />}>
            <Route path="sites" element={<SitesPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/employees")} />}>
            <Route path="employees" element={<EmployeesPage />} />
            <Route path="employees/:employeeId" element={<EmployeeDetailPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/teams")} />}>
            <Route path="teams" element={<TeamsPage />} />
            <Route path="teams/:teamId" element={<TeamDetailPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/users")} />}>
            <Route path="users" element={<UsersPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/schedules")} />}>
            <Route path="schedules" element={<SchedulesPage />} />
            <Route path="schedules/:scheduleId" element={<ScheduleDetailPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/absences")} />}>
            <Route path="absences" element={<AbsencesPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/holidays")} />}>
            <Route path="holidays" element={<HolidaysPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/rules")} />}>
            <Route path="rules" element={<RuleSetPage />} />
          </Route>
          <Route element={<RequireRole roles={rolesFor("/attendance")} />}>
            <Route path="attendance" element={<AttendanceDaysPage />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
