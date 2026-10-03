import ClearIcon from "@mui/icons-material/FilterAltOff";
import { Autocomplete, Button, MenuItem, Stack, TextField } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { useAuth } from "../auth/useAuth";
import {
  allActiveCompanies,
  allActiveEmployees,
  allActiveSites,
  allActiveTeams,
  keys,
} from "../features/org/api";
import type { ReportFilters } from "./reportFilters";

interface Props {
  value: ReportFilters;
  onChange: (next: ReportFilters) => void;
  /** Hide the period fields (e.g. the dashboard's "today" view). */
  period?: boolean;
  /** Filters that cannot be cleared (e.g. a required period). */
  required?: (keyof ReportFilters)[];
}

/** Company (Super-Admin), site, team, department, employee and period (FR-DSH-02). */
export function ReportFilterBar({ value, onChange, period = true, required = [] }: Props) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const isSuperAdmin = hasRole("SUPER_ADMIN");
  const company = value.company_id;
  const companies = useQuery({
    queryKey: [...keys.companies, "options"],
    queryFn: allActiveCompanies,
    enabled: isSuperAdmin,
  });
  const sites = useQuery({
    queryKey: [...keys.sites, "options", company],
    queryFn: () => allActiveSites(company),
  });
  const teams = useQuery({
    queryKey: [...keys.teams, "options", company],
    queryFn: () => allActiveTeams(company),
  });
  const employees = useQuery({
    queryKey: [...keys.employees, "options", company],
    queryFn: () => allActiveEmployees(company),
  });
  const set = (patch: ReportFilters) => onChange({ ...value, ...patch });
  const num = (v: string) => (v === "" ? undefined : Number(v));
  const departments = [
    ...new Set((employees.data ?? []).map((e) => e.department).filter((d): d is string => !!d)),
  ].sort();
  const selectedEmployee = (employees.data ?? []).find((e) => e.id === value.employee_id) ?? null;
  const clearable = Object.entries(value).some(
    ([k, v]) => v !== undefined && !required.includes(k as keyof ReportFilters),
  );

  return (
    <Stack
      direction={{ xs: "column", md: "row" }}
      gap={1.5}
      flexWrap="wrap"
      alignItems={{ md: "center" }}
      data-testid="report-filters"
    >
      {isSuperAdmin ? (
        <TextField
          select
          size="small"
          label={t("common.company")}
          value={value.company_id ?? ""}
          onChange={(e) =>
            set({ company_id: num(e.target.value), site_id: undefined, team_id: undefined })
          }
          sx={{ minWidth: 180 }}
        >
          <MenuItem value="">{t("common.all")}</MenuItem>
          {(companies.data ?? []).map((c) => (
            <MenuItem key={c.id} value={c.id}>
              {c.name}
            </MenuItem>
          ))}
        </TextField>
      ) : null}
      <TextField
        select
        size="small"
        label={t("filters.site")}
        value={value.site_id ?? ""}
        onChange={(e) => set({ site_id: num(e.target.value) })}
        sx={{ minWidth: 170 }}
      >
        <MenuItem value="">{t("common.all")}</MenuItem>
        {(sites.data ?? []).map((s) => (
          <MenuItem key={s.id} value={s.id}>
            {s.name}
          </MenuItem>
        ))}
      </TextField>
      <TextField
        select
        size="small"
        label={t("filters.team")}
        value={value.team_id ?? ""}
        onChange={(e) => set({ team_id: num(e.target.value) })}
        sx={{ minWidth: 170 }}
      >
        <MenuItem value="">{t("common.all")}</MenuItem>
        {(teams.data ?? []).map((team) => (
          <MenuItem key={team.id} value={team.id}>
            {team.name}
          </MenuItem>
        ))}
      </TextField>
      <TextField
        select
        size="small"
        label={t("filters.department")}
        value={value.department ?? ""}
        onChange={(e) => set({ department: e.target.value || undefined })}
        sx={{ minWidth: 160 }}
      >
        <MenuItem value="">{t("common.all")}</MenuItem>
        {departments.map((d) => (
          <MenuItem key={d} value={d}>
            {d}
          </MenuItem>
        ))}
      </TextField>
      <Autocomplete
        size="small"
        sx={{ minWidth: 230 }}
        options={employees.data ?? []}
        value={selectedEmployee}
        getOptionLabel={(e) => `${e.matricule} — ${e.last_name} ${e.first_name}`}
        isOptionEqualToValue={(a, b) => a.id === b.id}
        onChange={(_ev, e) => set({ employee_id: e?.id })}
        renderInput={(params) => <TextField {...params} label={t("filters.employee")} />}
      />
      {period ? (
        <>
          <TextField
            size="small"
            type="date"
            label={t("attendance.from")}
            value={value.date_from ?? ""}
            onChange={(e) => set({ date_from: e.target.value || undefined })}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            size="small"
            type="date"
            label={t("attendance.to")}
            value={value.date_to ?? ""}
            onChange={(e) => set({ date_to: e.target.value || undefined })}
            slotProps={{ inputLabel: { shrink: true } }}
          />
        </>
      ) : null}
      {clearable ? (
        <Button
          size="small"
          startIcon={<ClearIcon />}
          onClick={() =>
            onChange(Object.fromEntries(required.map((k) => [k, value[k]])) as ReportFilters)
          }
        >
          {t("filters.clear")}
        </Button>
      ) : null}
    </Stack>
  );
}
