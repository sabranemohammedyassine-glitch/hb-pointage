import { Chip, MenuItem, Stack, Tab, Tabs, TextField } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { PageHeader } from "../../components/PageHeader";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { useReportFilters } from "../../components/reportFilters";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import {
  type AttendanceDay,
  type Correction,
  keys as dayKeys,
  listCorrections,
} from "../attendance/api";
import { dayColumns } from "../attendance/columns";
import { DayDrawer } from "../attendance/DayDrawer";
import { frDateTime } from "../attendance/time";
import { ANOMALY_CODES, type AnomalyStatus, keys, listAnomalyDays, type QueueRow } from "./api";

/** A queue row flattened into its day, so the day columns apply. */
type Row = AttendanceDay & Pick<QueueRow, "codes" | "blocking_count">;

/** Queue of days with anomalies to process (FR-ANO-02, DE-WEB-08), and the manager
 * corrections waiting for HR confirmation (FR-VAL-06). */
export function AnomaliesPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState(0);
  const [filters, setFilters] = useReportFilters();
  const [code, setCode] = useState("");
  const [severity, setSeverity] = useState<"" | "BLOCKING" | "WARNING">("");
  const [status, setStatus] = useState<AnomalyStatus>("OPEN");
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [dayId, setDayId] = useState<number | null>(null);

  const queue = useQuery({
    queryKey: [...keys.queue, pagination, filters, code, severity, status],
    queryFn: () =>
      listAnomalyDays({
        ...pageQuery(pagination),
        ...filters,
        code: code || undefined,
        severity: severity || undefined,
        status,
      }),
    placeholderData: keepPreviousData,
    enabled: tab === 0,
  });
  const pending = useQuery({
    queryKey: [...dayKeys.corrections, "PENDING_HR", pagination, filters],
    queryFn: () => listCorrections({ ...pageQuery(pagination), ...filters, status: "PENDING_HR" }),
    placeholderData: keepPreviousData,
  });

  const columns: GridColDef<Row>[] = [
    ...(dayColumns(t).filter((c) =>
      ["work_date", "employee", "status", "actual_in", "actual_out"].includes(c.field),
    ) as GridColDef<Row>[]),
    {
      field: "codes",
      headerName: t("attendance.anomalies"),
      flex: 2,
      minWidth: 220,
      sortable: false,
      renderCell: (p) => (
        <Stack direction="row" gap={0.5} sx={{ py: 1, flexWrap: "wrap" }}>
          {p.row.codes.map((c) => (
            <Chip
              key={c}
              size="small"
              variant="outlined"
              color={p.row.blocking_count ? "error" : "default"}
              label={t(`attendance.anomalyCodes.${c}`, { defaultValue: c })}
            />
          ))}
        </Stack>
      ),
    },
  ];
  const correctionColumns: GridColDef<Correction>[] = [
    {
      field: "created_at",
      headerName: t("attendance.date"),
      width: 130,
      valueGetter: (_v, row) => frDateTime(row.created_at),
    },
    {
      field: "action",
      headerName: t("correction.action"),
      flex: 1,
      minWidth: 200,
      valueGetter: (_v, row) => t(`correction.actions.${row.action}`),
    },
    { field: "user_name", headerName: t("anomalies.author"), width: 170 },
    { field: "reason", headerName: t("common.reason"), flex: 2, minWidth: 220 },
  ];

  return (
    <>
      <PageHeader title={t("nav.anomalies")}>
        <ReportFilterBar
          value={filters}
          onChange={(f) => {
            setFilters(f);
            setPagination(DEFAULT_PAGINATION);
          }}
        />
      </PageHeader>
      <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label={t("nav.anomalies")} />
        <Tab label={`${t("attendance.pendingHr")} (${pending.data?.total ?? 0})`} />
      </Tabs>
      {tab === 0 ? (
        <>
          <Stack direction={{ xs: "column", sm: "row" }} gap={1.5} sx={{ mb: 2 }}>
            <TextField
              select
              size="small"
              label={t("correction.anomaly")}
              value={code}
              onChange={(e) => setCode(e.target.value)}
              sx={{ minWidth: 220 }}
            >
              <MenuItem value="">{t("common.all")}</MenuItem>
              {ANOMALY_CODES.map((c) => (
                <MenuItem key={c} value={c}>
                  {t(`attendance.anomalyCodes.${c}`, { defaultValue: c })}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              size="small"
              label={t("anomalies.severity")}
              value={severity}
              onChange={(e) => setSeverity(e.target.value as "" | "BLOCKING" | "WARNING")}
              sx={{ minWidth: 160 }}
            >
              <MenuItem value="">{t("common.all")}</MenuItem>
              <MenuItem value="BLOCKING">{t("anomalies.blocking")}</MenuItem>
              <MenuItem value="WARNING">{t("anomalies.warning")}</MenuItem>
            </TextField>
            <TextField
              select
              size="small"
              label={t("common.status")}
              value={status}
              onChange={(e) => setStatus(e.target.value as AnomalyStatus)}
              sx={{ minWidth: 160 }}
            >
              {(["OPEN", "RESOLVED", "DISMISSED"] as AnomalyStatus[]).map((s) => (
                <MenuItem key={s} value={s}>
                  {t(`attendance.anomalyStatuses.${s}`)}
                </MenuItem>
              ))}
            </TextField>
          </Stack>
          <ResourceTable
            rows={(queue.data?.items ?? []).map((r) => ({
              ...r.day,
              codes: r.codes,
              blocking_count: r.blocking_count,
            }))}
            total={queue.data?.total ?? 0}
            loading={queue.isFetching}
            error={queue.error}
            columns={columns}
            pagination={pagination}
            onPaginationChange={setPagination}
            onRowClick={(row) => setDayId(row.id)}
          />
        </>
      ) : (
        <ResourceTable
          rows={pending.data?.items ?? []}
          total={pending.data?.total ?? 0}
          loading={pending.isFetching}
          error={pending.error}
          columns={correctionColumns}
          pagination={pagination}
          onPaginationChange={setPagination}
          onRowClick={(row) => setDayId(row.attendance_day_id)}
        />
      )}
      <DayDrawer dayId={dayId} onClose={() => setDayId(null)} />
    </>
  );
}
