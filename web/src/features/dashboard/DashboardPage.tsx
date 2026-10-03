import {
  Alert,
  Box,
  Button,
  Card,
  CardActionArea,
  CardContent,
  Chip,
  Grid2 as Grid,
  List,
  ListItemButton,
  ListItemText,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import { BarChart } from "@mui/x-charts/BarChart";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link as RouterLink } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { errorMessage } from "../../components/errors";
import { PageHeader } from "../../components/PageHeader";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { monthOf, useReportFilters } from "../../components/reportFilters";
import { DayDrawer } from "../attendance/DayDrawer";
import { frDate } from "../attendance/time";
import { todayIso } from "../org/api";
import { formatMinutes } from "../planning/api";
import { getToday, getTotals, keys, type Today } from "./api";

export const REFRESH_MS = 60_000; // FR-DSH-01: at least every minute

type Tile = keyof Today["counts"];
const TILES: { key: Tile; color: string; link?: string }[] = [
  { key: "expected", color: "text.primary" },
  { key: "present", color: "info.main" },
  { key: "exited", color: "success.main" },
  { key: "late", color: "warning.main" },
  { key: "absent", color: "error.main" },
  { key: "not_arrived", color: "warning.dark" },
  { key: "anomaly", color: "error.dark", link: "/anomalies" },
  { key: "excused", color: "text.secondary" },
];

const hours = (m: number) => Math.round((m / 60) * 10) / 10;

/** Today's KPIs, anomaly days to process and period totals (FR-DSH-01…04, DE-WEB-02). */
export function DashboardPage() {
  const { t } = useTranslation();
  const { me } = useAuth();
  const [filters, setFilters] = useReportFilters(monthOf(todayIso()));
  const [dayId, setDayId] = useState<number | null>(null);
  // Today's tiles ignore the period; the totals use it.
  const scopeFilters = { ...filters, date_from: undefined, date_to: undefined };

  const today = useQuery({
    queryKey: [...keys.today, scopeFilters],
    queryFn: () => getToday(scopeFilters),
    refetchInterval: REFRESH_MS,
  });
  const totals = useQuery({
    queryKey: [...keys.totals, filters],
    queryFn: () => getTotals(filters),
    enabled: !!filters.date_from && !!filters.date_to,
  });
  const tt = totals.data?.totals;
  const retainedByCat = tt?.ot_retained_by_category ?? {};
  const candidateByCat = tt?.ot_candidate_by_category ?? {};
  const series = totals.data?.series ?? [];

  return (
    <>
      <PageHeader title={t("dashboard.title")}>
        <ReportFilterBar value={filters} onChange={setFilters} />
      </PageHeader>
      <Typography color="text.secondary" sx={{ mb: 1 }}>
        {me ? `${me.full_name} · ` : ""}
        {t("dashboard.today", { date: frDate(today.data?.date ?? todayIso()) })}
        {today.data
          ? ` · ${t("dashboard.updated", {
              time: new Date(today.data.generated_at).toLocaleTimeString("fr-FR", {
                hour: "2-digit",
                minute: "2-digit",
              }),
            })}`
          : ""}
      </Typography>
      {today.error ? <Alert severity="error">{errorMessage(today.error, t)}</Alert> : null}
      <Grid container spacing={1.5} sx={{ mb: 3 }}>
        {TILES.map((tile) => {
          const content = (
            <CardContent>
              <Typography variant="h4" sx={{ color: tile.color }} data-testid={`tile-${tile.key}`}>
                {today.data ? today.data.counts[tile.key] : "–"}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t(`dashboard.tiles.${tile.key}`)}
              </Typography>
            </CardContent>
          );
          return (
            <Grid key={tile.key} size={{ xs: 6, sm: 3, lg: 1.5 }}>
              <Card variant="outlined">
                {tile.link ? (
                  <CardActionArea component={RouterLink} to={tile.link}>
                    {content}
                  </CardActionArea>
                ) : (
                  content
                )}
              </Card>
            </Grid>
          );
        })}
      </Grid>

      <Grid container spacing={2}>
        <Grid size={{ xs: 12, md: 5 }}>
          <Paper variant="outlined" sx={{ p: 2, height: "100%" }}>
            <Stack direction="row" justifyContent="space-between" alignItems="center">
              <Typography variant="h6" component="h2">
                {t("dashboard.anomalyDays")}
              </Typography>
              <Button component={RouterLink} to="/anomalies" size="small">
                {t("dashboard.seeAll")}
              </Button>
            </Stack>
            {today.data && (today.data.anomaly_days ?? []).length === 0 ? (
              <Typography color="text.secondary" sx={{ mt: 1 }}>
                {t("dashboard.noAnomalies")}
              </Typography>
            ) : null}
            <List dense>
              {(today.data?.anomaly_days ?? []).map((row) => (
                <ListItemButton key={row.day.id} onClick={() => setDayId(row.day.id)}>
                  <ListItemText
                    primary={`${frDate(row.day.work_date)} · ${row.day.matricule} — ${row.day.employee_name}`}
                    secondary={
                      <Stack component="span" direction="row" gap={0.5} flexWrap="wrap">
                        {row.codes.map((c) => (
                          <Chip
                            key={c}
                            component="span"
                            size="small"
                            variant="outlined"
                            color={row.blocking_count ? "error" : "default"}
                            label={t(`attendance.anomalyCodes.${c}`, { defaultValue: c })}
                          />
                        ))}
                      </Stack>
                    }
                  />
                </ListItemButton>
              ))}
            </List>
          </Paper>
        </Grid>
        <Grid size={{ xs: 12, md: 7 }}>
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="h6" component="h2">
              {t("dashboard.totals")}{" "}
              <Typography component="span" color="text.secondary">
                ({frDate(filters.date_from)} – {frDate(filters.date_to)})
              </Typography>
            </Typography>
            {totals.error ? <Alert severity="error">{errorMessage(totals.error, t)}</Alert> : null}
            {tt ? (
              <>
                <Grid container spacing={1} sx={{ my: 1 }}>
                  {(
                    [
                      ["normal", formatMinutes(tt.normal_min)],
                      ["otRetained", formatMinutes(tt.ot_retained_min)],
                      ["otPending", formatMinutes(tt.ot_pending_min)],
                      ["otCandidate", formatMinutes(tt.ot_candidate_min)],
                      ["late", formatMinutes(tt.late_retained_min)],
                      ["early", formatMinutes(tt.early_retained_min)],
                      ["absences", String(tt.absent_days)],
                      ["openAnomalies", String(tt.open_anomalies)],
                    ] as const
                  ).map(([key, value]) => (
                    <Grid key={key} size={{ xs: 6, sm: 3 }}>
                      <Typography variant="caption" color="text.secondary" component="div">
                        {t(`dashboard.${key}`)}
                      </Typography>
                      <Typography variant="subtitle1" data-testid={`total-${key}`}>
                        {value || "0h00"}
                      </Typography>
                    </Grid>
                  ))}
                </Grid>
                {series.length > 0 ? (
                  <Box sx={{ height: 260 }}>
                    <BarChart
                      height={260}
                      xAxis={[
                        {
                          scaleType: "band",
                          data: series.map((s) => frDate(s.date).slice(0, 5)),
                        },
                      ]}
                      yAxis={[{ label: t("dashboard.hours") }]}
                      series={[
                        {
                          label: t("dashboard.normal"),
                          data: series.map((s) => hours(s.normal_min ?? 0)),
                          stack: "h",
                          color: "#1565c0",
                        },
                        {
                          label: t("dashboard.otRetained"),
                          data: series.map((s) => hours(s.ot_retained_min ?? 0)),
                          stack: "h",
                          color: "#2e7d32",
                        },
                        {
                          label: t("dashboard.otPending"),
                          data: series.map((s) =>
                            hours((s.ot_candidate_min ?? 0) - (s.ot_retained_min ?? 0)),
                          ),
                          stack: "h",
                          color: "#ed6c02",
                        },
                      ]}
                      margin={{ left: 50, right: 10, top: 40, bottom: 30 }}
                    />
                  </Box>
                ) : null}
                <Typography variant="subtitle2" sx={{ mt: 2 }}>
                  {t("dashboard.byCategory")}
                </Typography>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>{t("dashboard.category")}</TableCell>
                      <TableCell align="right">{t("dashboard.premium")}</TableCell>
                      <TableCell align="right">{t("dashboard.candidate")}</TableCell>
                      <TableCell align="right">{t("dashboard.retained")}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {(totals.data?.categories ?? []).map((c) => (
                      <TableRow key={c.code}>
                        <TableCell>{c.label}</TableCell>
                        <TableCell align="right">+{Number(c.premium_pct)} %</TableCell>
                        <TableCell align="right">
                          {formatMinutes(candidateByCat[c.code] ?? 0)}
                        </TableCell>
                        <TableCell align="right">
                          {formatMinutes(retainedByCat[c.code] ?? 0)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </>
            ) : null}
          </Paper>
        </Grid>
      </Grid>
      <DayDrawer dayId={dayId} onClose={() => setDayId(null)} />
    </>
  );
}
