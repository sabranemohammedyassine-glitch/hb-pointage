import { Chip, Stack, Tooltip } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import type { TFunction } from "i18next";

import { formatMinutes, formatTime } from "../planning/api";
import type { AttendanceDay } from "./api";
import { STATUS_COLORS } from "./format";
import { frDate } from "./time";

const mins = (m: number | null | undefined) => (m ? formatMinutes(m) : "");

/** The SRS §4.13 daily columns, shared by the grid, the queue and the history. */
export function dayColumns(t: TFunction, withEmployee = true): GridColDef<AttendanceDay>[] {
  const cols: GridColDef<AttendanceDay>[] = [
    {
      field: "work_date",
      headerName: t("attendance.date"),
      width: 100,
      valueGetter: (_v, row) => frDate(row.work_date),
    },
  ];
  if (withEmployee) {
    cols.push({
      field: "employee",
      headerName: t("attendance.employee"),
      flex: 2,
      minWidth: 180,
      sortable: false,
      valueGetter: (_v, row) => `${row.matricule} — ${row.employee_name}`,
    });
  }
  cols.push(
    {
      field: "status",
      headerName: t("common.status"),
      width: 150,
      renderCell: (p) => (
        <Chip
          size="small"
          color={STATUS_COLORS[p.row.status] ?? "default"}
          label={t(`attendance.statuses.${p.row.status}`)}
        />
      ),
    },
    {
      field: "expected_in",
      headerName: t("attendance.expectedIn"),
      width: 90,
      valueGetter: (_v, row) => formatTime(row.expected_in),
    },
    {
      field: "actual_in",
      headerName: t("attendance.actualIn"),
      width: 90,
      valueGetter: (_v, row) => formatTime(row.actual_in),
    },
    {
      field: "expected_out",
      headerName: t("attendance.expectedOut"),
      width: 90,
      valueGetter: (_v, row) => formatTime(row.expected_out),
    },
    {
      field: "actual_out",
      headerName: t("attendance.actualOut"),
      width: 90,
      valueGetter: (_v, row) => formatTime(row.actual_out),
    },
    {
      field: "late_retained_min",
      headerName: t("attendance.late"),
      width: 75,
      valueGetter: (_v, row) => mins(row.late_retained_min),
    },
    {
      field: "early_retained_min",
      headerName: t("attendance.early"),
      width: 90,
      valueGetter: (_v, row) => mins(row.early_retained_min),
    },
    {
      field: "gross_min",
      headerName: t("attendance.gross"),
      width: 70,
      valueGetter: (_v, row) => mins(row.gross_min),
    },
    {
      field: "break_min",
      headerName: t("attendance.break"),
      width: 70,
      valueGetter: (_v, row) => mins(row.break_min),
    },
    {
      field: "net_min",
      headerName: t("attendance.net"),
      width: 70,
      valueGetter: (_v, row) => mins(row.net_min),
    },
    {
      field: "normal_min",
      headerName: t("attendance.normal"),
      width: 75,
      valueGetter: (_v, row) => mins(row.normal_min),
    },
    {
      field: "surplus_net_min",
      headerName: t("attendance.surplus"),
      width: 75,
      valueGetter: (_v, row) => mins(row.surplus_net_min),
    },
    {
      field: "ot_retained_min",
      headerName: t("attendance.retained"),
      width: 110,
      sortable: false,
      renderCell: (p) => {
        const r = p.row;
        if (!r.ot_candidate_min) return "";
        const detail = Object.entries(r.ot_by_category)
          .map(([code, m]) => `${code} ${formatMinutes(m)}`)
          .join(", ");
        const retained = r.ot_retained_min === null ? "…" : formatMinutes(r.ot_retained_min);
        return (
          <Tooltip
            title={`${t("attendance.candidate")} ${formatMinutes(r.ot_candidate_min)} · ${detail}`}
          >
            <span>
              {retained} / {formatMinutes(r.ot_candidate_min)}
            </span>
          </Tooltip>
        );
      },
    },
    {
      field: "anomalies",
      headerName: t("attendance.anomalies"),
      flex: 1,
      minWidth: 170,
      sortable: false,
      renderCell: (p) => (
        <Stack direction="row" gap={0.5} sx={{ py: 1, flexWrap: "wrap" }}>
          {(p.row.anomalies ?? [])
            .filter((a) => a.status === "OPEN")
            .map((a) => (
              <Chip
                key={a.id}
                size="small"
                variant="outlined"
                color={a.severity === "BLOCKING" ? "error" : "default"}
                label={t(`attendance.anomalyCodes.${a.code}`, { defaultValue: a.code })}
              />
            ))}
        </Stack>
      ),
    },
  );
  return cols;
}
