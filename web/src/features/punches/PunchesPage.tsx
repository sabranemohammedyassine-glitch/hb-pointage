import MapIcon from "@mui/icons-material/Map";
import TableRowsIcon from "@mui/icons-material/TableRows";
import {
  Chip,
  FormControlLabel,
  Stack,
  Switch,
  Tab,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { PageHeader } from "../../components/PageHeader";
import { PunchMap } from "../../components/PunchMap";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { useReportFilters } from "../../components/reportFilters";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { frDateTime } from "../attendance/time";
import { allActiveSites, keys as orgKeys, todayIso } from "../org/api";
import { addDays } from "../planning/api";
import { dayRange, keys, listPunches, listRejected, type PunchRow, type RejectedRow } from "./api";

/** Raw punches with their full metadata, as a table or a map (FR-DSH-06, DE-WEB-06), and
 * the refused attempts (FR-PNT-10). */
export function PunchesPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canSeeRejected = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const [tab, setTab] = useState(0);
  const [view, setView] = useState<"table" | "map">("table");
  const [filters, setFilters] = useReportFilters({
    date_from: addDays(todayIso(), -6),
    date_to: todayIso(),
  });
  const [flags, setFlags] = useState({
    anomalies_only: false,
    mock_only: false,
    offline_only: false,
  });
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const range = dayRange(filters.date_from, filters.date_to);

  const punches = useQuery({
    queryKey: [...keys.punches, pagination, filters, flags],
    queryFn: () =>
      listPunches({
        ...pageQuery(pagination),
        employee_id: filters.employee_id,
        site_id: filters.site_id,
        ...flags,
        ...range,
      }),
    placeholderData: keepPreviousData,
    enabled: tab === 0,
  });
  const rejected = useQuery({
    queryKey: [...keys.rejected, pagination, filters],
    queryFn: () =>
      listRejected({ ...pageQuery(pagination), employee_id: filters.employee_id, ...range }),
    placeholderData: keepPreviousData,
    enabled: tab === 1,
  });
  const sites = useQuery({
    queryKey: [...orgKeys.sites, "options"],
    queryFn: () => allActiveSites(),
  });

  const who = (row: { matricule?: string; employee_name?: string }) =>
    `${row.matricule ?? ""} — ${row.employee_name ?? ""}`;
  const position = (row: { distance_m: number | null; accuracy_m: number | null }) =>
    [
      row.distance_m !== null ? `${Math.round(row.distance_m)} m` : "",
      row.accuracy_m !== null ? `±${Math.round(row.accuracy_m)} m` : "",
    ]
      .filter(Boolean)
      .join(" ");

  const columns: GridColDef<PunchRow>[] = [
    {
      field: "event_time",
      headerName: t("punches.time"),
      width: 120,
      valueGetter: (_v, row) => frDateTime(row.event_time),
    },
    {
      field: "employee",
      headerName: t("attendance.employee"),
      flex: 1,
      minWidth: 180,
      valueGetter: (_v, row) => who(row),
    },
    {
      field: "punch_type",
      headerName: t("punches.type"),
      width: 80,
      valueGetter: (_v, row) => t(`correction.${row.punch_type === "IN" ? "in" : "out"}`),
    },
    { field: "site_name", headerName: t("attendance.site"), width: 150 },
    {
      field: "source",
      headerName: t("attendance.source"),
      width: 120,
      valueGetter: (_v, row) => t(`attendance.sources.${row.source}`, { defaultValue: row.source }),
    },
    {
      field: "position",
      headerName: t("attendance.distance"),
      width: 130,
      valueGetter: (_v, row) => position(row),
    },
    {
      field: "flags",
      headerName: t("attendance.anomalies"),
      flex: 1,
      minWidth: 200,
      sortable: false,
      renderCell: (p) => (
        <Stack direction="row" gap={0.5} sx={{ py: 1, flexWrap: "wrap" }}>
          {p.row.offline ? <Chip size="small" label={t("attendance.offline")} /> : null}
          {p.row.mock_location ? (
            <Chip size="small" color="error" label={t("attendance.mock")} />
          ) : null}
          {(p.row.anomaly_code ?? "")
            .split(",")
            .filter((c) => c && c !== "MOCK_LOCATION")
            .map((c) => (
              <Chip
                key={c}
                size="small"
                variant="outlined"
                label={t(`attendance.anomalyCodes.${c}`, { defaultValue: c })}
              />
            ))}
        </Stack>
      ),
    },
  ];
  const rejectedColumns: GridColDef<RejectedRow>[] = [
    {
      field: "attempted_at",
      headerName: t("punches.time"),
      width: 120,
      valueGetter: (_v, row) => frDateTime(row.attempted_at),
    },
    {
      field: "employee",
      headerName: t("attendance.employee"),
      flex: 1,
      minWidth: 180,
      valueGetter: (_v, row) => who(row),
    },
    { field: "punch_type", headerName: t("punches.type"), width: 80 },
    { field: "site_name", headerName: t("attendance.site"), width: 150 },
    {
      field: "reason",
      headerName: t("punches.reason"),
      width: 190,
      valueGetter: (_v, row) => t(`errors.codes.${row.reason}`, { defaultValue: row.reason }),
    },
    {
      field: "position",
      headerName: t("attendance.distance"),
      width: 130,
      valueGetter: (_v, row) => position(row),
    },
  ];

  const rows = punches.data?.items ?? [];
  const siteIds = new Set(rows.map((r) => r.site_id));
  return (
    <>
      <PageHeader
        title={t("punches.title")}
        actions={
          tab === 0 ? (
            <ToggleButtonGroup
              size="small"
              exclusive
              value={view}
              onChange={(_e, v: "table" | "map" | null) => v && setView(v)}
            >
              <ToggleButton value="table" aria-label={t("common.table")}>
                <TableRowsIcon fontSize="small" />
              </ToggleButton>
              <ToggleButton value="map" aria-label={t("common.map")}>
                <MapIcon fontSize="small" />
              </ToggleButton>
            </ToggleButtonGroup>
          ) : null
        }
      >
        <ReportFilterBar value={filters} onChange={setFilters} />
      </PageHeader>
      {canSeeRejected ? (
        <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} sx={{ mb: 1 }}>
          <Tab label={t("punches.raw")} />
          <Tab label={t("punches.rejected")} />
        </Tabs>
      ) : null}
      {tab === 0 ? (
        <>
          <Stack direction="row" gap={2} flexWrap="wrap" sx={{ mb: 1 }}>
            {(["anomalies_only", "mock_only", "offline_only"] as const).map((k) => (
              <FormControlLabel
                key={k}
                control={
                  <Switch
                    size="small"
                    checked={flags[k]}
                    onChange={(e) => setFlags((f) => ({ ...f, [k]: e.target.checked }))}
                  />
                }
                label={t(`punches.${k.replace("_only", "Only")}`)}
              />
            ))}
          </Stack>
          {view === "map" ? (
            <Stack gap={1} sx={{ mb: 2 }}>
              <PunchMap
                height={420}
                sites={(sites.data ?? []).filter((s) => siteIds.has(s.id))}
                points={rows.map((r) => ({
                  id: r.id,
                  lat: r.lat,
                  lng: r.lng,
                  kind: r.punch_type,
                  label: `${who(r)} · ${r.punch_type} ${frDateTime(r.event_time)}`,
                }))}
              />
              <Typography variant="caption" color="text.secondary">
                {rows.some((r) => r.lat !== null) ? t("punches.mapHelp") : t("punches.noPosition")}
              </Typography>
            </Stack>
          ) : null}
          <ResourceTable
            rows={rows}
            total={punches.data?.total ?? 0}
            loading={punches.isFetching}
            error={punches.error}
            columns={columns}
            pagination={pagination}
            onPaginationChange={setPagination}
          />
        </>
      ) : (
        <ResourceTable
          rows={rejected.data?.items ?? []}
          total={rejected.data?.total ?? 0}
          loading={rejected.isFetching}
          error={rejected.error}
          columns={rejectedColumns}
          pagination={pagination}
          onPaginationChange={setPagination}
        />
      )}
    </>
  );
}
