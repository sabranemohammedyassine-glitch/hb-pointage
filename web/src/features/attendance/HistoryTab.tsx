import {
  Alert,
  Box,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { DataGrid } from "@mui/x-data-grid";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { errorMessage } from "../../components/errors";
import { monthOf } from "../../components/reportFilters";
import { todayIso } from "../org/api";
import { formatMinutes } from "../planning/api";
import { getHistory } from "./api";
import { dayColumns } from "./columns";
import { DayDrawer } from "./DayDrawer";

/** Employee history (FR-DSH-05): the month's days and weekly/monthly totals (FR-CAL-09). */
export function HistoryTab({ employeeId }: { employeeId: number }) {
  const { t } = useTranslation();
  const [month, setMonth] = useState(todayIso().slice(0, 7));
  const [dayId, setDayId] = useState<number | null>(null);
  const period = monthOf(`${month}-01`);
  const query = useQuery({
    queryKey: ["history", employeeId, month],
    queryFn: () => getHistory(employeeId, period.date_from, period.date_to),
    placeholderData: keepPreviousData,
  });
  const h = query.data;

  return (
    <Stack spacing={2}>
      <TextField
        type="month"
        size="small"
        label={t("attendance.month")}
        value={month}
        onChange={(e) => e.target.value && setMonth(e.target.value)}
        slotProps={{ inputLabel: { shrink: true } }}
        sx={{ maxWidth: 200 }}
      />
      {query.error ? <Alert severity="error">{errorMessage(query.error, t)}</Alert> : null}
      {h ? (
        <>
          <Paper variant="outlined" sx={{ overflowX: "auto" }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>{t("attendance.weeks")}</TableCell>
                  <TableCell align="right">{t("dashboard.worked")}</TableCell>
                  <TableCell align="right">{t("attendance.net")}</TableCell>
                  <TableCell align="right">{t("attendance.normal")}</TableCell>
                  <TableCell align="right">{t("attendance.retained")}</TableCell>
                  <TableCell align="right">{t("attendance.late")}</TableCell>
                  <TableCell align="right">{t("attendance.base")}</TableCell>
                  <TableCell align="right">{t("attendance.overBase")}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {[...h.weeks, ...h.months].map((w) => (
                  <TableRow key={w.key}>
                    <TableCell sx={w.key.includes("W") ? undefined : { fontWeight: 600 }}>
                      {w.key}
                    </TableCell>
                    <TableCell align="right">{w.worked_days}</TableCell>
                    <TableCell align="right">{formatMinutes(w.net_min)}</TableCell>
                    <TableCell align="right">{formatMinutes(w.normal_min)}</TableCell>
                    <TableCell align="right">{formatMinutes(w.ot_retained_min)}</TableCell>
                    <TableCell align="right">{formatMinutes(w.late_retained_min)}</TableCell>
                    <TableCell align="right">{formatMinutes(w.base_min)}</TableCell>
                    <TableCell align="right">{formatMinutes(w.over_base_min)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
          <Typography variant="subtitle2">{t("attendance.history")}</Typography>
          <Box>
            <Paper variant="outlined">
              <DataGrid
                autoHeight
                rows={h.days}
                columns={dayColumns(t, false)}
                loading={query.isFetching}
                disableRowSelectionOnClick
                disableColumnMenu
                hideFooter={h.days.length <= 100}
                onRowClick={(p) => setDayId(p.row.id)}
                sx={{ border: 0, "& .MuiDataGrid-row": { cursor: "pointer" } }}
              />
            </Paper>
          </Box>
        </>
      ) : null}
      <DayDrawer dayId={dayId} onClose={() => setDayId(null)} />
    </Stack>
  );
}
