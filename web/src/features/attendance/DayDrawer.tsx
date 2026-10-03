import CloseIcon from "@mui/icons-material/Close";
import EditIcon from "@mui/icons-material/Edit";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Divider,
  Drawer,
  Grid2 as Grid,
  IconButton,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
  useMediaQuery,
  useTheme,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { TFunction } from "i18next";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { errorMessage } from "../../components/errors";
import { useNotify } from "../../components/Notifier";
import { PunchMap } from "../../components/PunchMap";
import { ReasonDialog } from "../../components/ReasonDialog";
import { allActiveSites, keys as orgKeys } from "../org/api";
import { formatMinutes, formatTime } from "../planning/api";
import {
  confirmCorrection,
  type Correction,
  type DayDetail,
  getDayDetail,
  keys,
  rejectCorrection,
  revertCorrection,
} from "./api";
import { CorrectionDialog, type CorrectionForm } from "./CorrectionDialog";
import { STATUS_COLORS } from "./format";
import { frDate, frDateTime } from "./time";

interface Props {
  dayId: number | null;
  onClose: () => void;
}

function Figure({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <Grid size={{ xs: 6, sm: 3 }}>
      <Typography variant="caption" color="text.secondary" component="div">
        {label}
      </Typography>
      <Typography variant="body2">{value || "—"}</Typography>
    </Grid>
  );
}

function correctionSummary(c: Correction, t: TFunction): string {
  const v = c.new_value ?? {};
  if (typeof v.event_time === "string") return frDateTime(v.event_time);
  if (typeof v.site_name === "string") return v.site_name;
  if (typeof v.absence_type === "string") return t(`absence.types.${v.absence_type}`);
  if (typeof v.code === "string")
    return t(`attendance.anomalyCodes.${v.code}`, { defaultValue: v.code });
  return "";
}

/** Day detail (DE-WEB-07): figures, punches and map, anomalies, corrections, audit. */
export function DayDrawer({ dayId, onClose }: Props) {
  const { t } = useTranslation();
  const theme = useTheme();
  const narrow = useMediaQuery(theme.breakpoints.down("md"));
  const { hasRole } = useAuth();
  const isHr = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const qc = useQueryClient();
  const notify = useNotify();
  const [correcting, setCorrecting] = useState<Partial<CorrectionForm> | null>(null);
  const [reverting, setReverting] = useState<Correction | null>(null);
  const [rejecting, setRejecting] = useState<Correction | null>(null);

  const query = useQuery({
    queryKey: keys.day(dayId ?? 0),
    queryFn: () => getDayDetail(dayId as number),
    enabled: dayId !== null,
  });
  const sites = useQuery({
    queryKey: [...orgKeys.sites, "options"],
    queryFn: () => allActiveSites(),
  });

  const refresh = (day?: DayDetail) => {
    if (day) qc.setQueryData(keys.day(day.id), day);
    void qc.invalidateQueries({ queryKey: keys.days });
    void qc.invalidateQueries({ queryKey: ["anomalies"] });
    void qc.invalidateQueries({ queryKey: ["dashboard"] });
    void qc.invalidateQueries({ queryKey: ["ot-validations"] });
    void qc.invalidateQueries({ queryKey: keys.corrections });
    if (dayId !== null) void qc.invalidateQueries({ queryKey: keys.day(dayId) });
  };
  const onError = (e: unknown) => notify(errorMessage(e, t), "error");
  const revert = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => revertCorrection(id, reason),
    onSuccess: () => {
      notify(t("attendance.reverted"));
      setReverting(null);
      refresh();
    },
  });
  const confirm = useMutation({
    mutationFn: (id: number) => confirmCorrection(id),
    onSuccess: () => {
      notify(t("attendance.confirmed"));
      refresh();
    },
    onError,
  });
  const reject = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => rejectCorrection(id, reason),
    onSuccess: () => {
      notify(t("attendance.rejected"));
      setRejecting(null);
      refresh();
    },
  });

  const d = query.data;
  const canCorrect = !!d && !d.locked && (isHr || d.manager_can_correct);

  return (
    <Drawer
      anchor="right"
      open={dayId !== null}
      onClose={onClose}
      // Above the app bar, which sits above the permanent navigation drawer.
      sx={{ zIndex: (th) => th.zIndex.drawer + 2 }}
      slotProps={{ paper: { sx: { width: narrow ? "100%" : 760 } } }}
    >
      <Box sx={{ p: 2 }}>
        <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ mb: 1 }}>
          <Typography variant="h6" component="h2">
            {d ? `${d.matricule} — ${d.employee_name}` : t("attendance.detail")}
          </Typography>
          <IconButton aria-label={t("common.close")} onClick={onClose}>
            <CloseIcon />
          </IconButton>
        </Stack>
        {query.isLoading ? <CircularProgress size={24} /> : null}
        {query.error ? <Alert severity="error">{errorMessage(query.error, t)}</Alert> : null}
        {d ? (
          <Stack spacing={2}>
            <Stack direction="row" gap={1} alignItems="center" flexWrap="wrap">
              <Typography variant="subtitle1">
                {t("attendance.day", { date: frDate(d.work_date) })}
              </Typography>
              <Chip
                size="small"
                color={STATUS_COLORS[d.status] ?? "default"}
                label={t(`attendance.statuses.${d.status}`)}
              />
              {d.validation_status && d.validation_status !== "NOT_REQUIRED" ? (
                <Chip
                  size="small"
                  variant="outlined"
                  label={`${t("attendance.validation")} : ${t(`attendance.validationStatuses.${d.validation_status}`)}`}
                />
              ) : null}
              {d.site ? <Chip size="small" variant="outlined" label={d.site.name} /> : null}
              <Box sx={{ flex: 1 }} />
              {canCorrect ? (
                <Button
                  variant="contained"
                  size="small"
                  startIcon={<EditIcon />}
                  onClick={() => setCorrecting({})}
                >
                  {t("attendance.correct")}
                </Button>
              ) : null}
            </Stack>
            {d.locked ? <Alert severity="info">{t("attendance.locked")}</Alert> : null}

            <Grid container spacing={1.5}>
              <Figure label={t("attendance.expectedIn")} value={formatTime(d.expected_in)} />
              <Figure label={t("attendance.actualIn")} value={formatTime(d.actual_in)} />
              <Figure label={t("attendance.expectedOut")} value={formatTime(d.expected_out)} />
              <Figure label={t("attendance.actualOut")} value={formatTime(d.actual_out)} />
              <Figure label={t("attendance.late")} value={formatMinutes(d.late_retained_min)} />
              <Figure label={t("attendance.early")} value={formatMinutes(d.early_retained_min)} />
              <Figure label={t("attendance.gross")} value={formatMinutes(d.gross_min)} />
              <Figure label={t("attendance.break")} value={formatMinutes(d.break_min)} />
              <Figure label={t("attendance.net")} value={formatMinutes(d.net_min)} />
              <Figure label={t("attendance.normal")} value={formatMinutes(d.normal_min)} />
              <Figure label={t("attendance.surplus")} value={formatMinutes(d.surplus_net_min)} />
              <Figure label={t("attendance.candidate")} value={formatMinutes(d.ot_candidate_min)} />
              <Figure
                label={t("attendance.retained")}
                value={d.ot_retained_min === null ? "" : formatMinutes(d.ot_retained_min)}
              />
            </Grid>

            <Divider />
            <Typography variant="subtitle2">{t("attendance.allAnomalies")}</Typography>
            {d.all_anomalies.filter((a) => a.status !== "AUTO_CLEARED").length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                {t("common.none")}
              </Typography>
            ) : (
              <Stack gap={1}>
                {d.all_anomalies
                  .filter((a) => a.status !== "AUTO_CLEARED")
                  .map((a) => (
                    <Stack key={a.id} direction="row" gap={1} alignItems="center">
                      <Chip
                        size="small"
                        color={
                          a.status === "OPEN"
                            ? a.severity === "BLOCKING"
                              ? "error"
                              : "warning"
                            : "default"
                        }
                        label={t(`attendance.anomalyCodes.${a.code}`, { defaultValue: a.code })}
                      />
                      <Typography variant="caption" color="text.secondary">
                        {t(`attendance.anomalyStatuses.${a.status}`)}
                        {a.comment ? ` · ${a.comment}` : ""}
                      </Typography>
                      {a.status === "OPEN" && canCorrect ? (
                        <Button
                          size="small"
                          onClick={() =>
                            setCorrecting({ action: "DISMISS_ANOMALY", anomaly_id: String(a.id) })
                          }
                        >
                          {t("attendance.dismiss")}
                        </Button>
                      ) : null}
                    </Stack>
                  ))}
              </Stack>
            )}

            <Divider />
            <Typography variant="subtitle2">{t("attendance.punches")}</Typography>
            <Box sx={{ overflowX: "auto" }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>{t("punches.type")}</TableCell>
                    <TableCell>{t("attendance.raw")}</TableCell>
                    <TableCell>{t("attendance.effective")}</TableCell>
                    <TableCell>{t("attendance.source")}</TableCell>
                    <TableCell>{t("attendance.distance")}</TableCell>
                    <TableCell>{t("attendance.anomalies")}</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {d.punches.map((p) => (
                    <TableRow key={p.id} sx={p.removed ? { opacity: 0.5 } : undefined}>
                      <TableCell>
                        {t(`correction.${p.punch_type === "IN" ? "in" : "out"}`)}
                      </TableCell>
                      <TableCell>{frDateTime(p.event_time)}</TableCell>
                      <TableCell>
                        {p.removed ? (
                          <Chip size="small" label={t("attendance.removed")} />
                        ) : p.adjusted ? (
                          <Chip
                            size="small"
                            color="warning"
                            label={`${t("attendance.adjusted")} ${frDateTime(p.effective_time)}`}
                          />
                        ) : (
                          frDateTime(p.effective_time)
                        )}
                      </TableCell>
                      <TableCell>
                        {t(`attendance.sources.${p.source}`, { defaultValue: p.source })}
                        {p.offline ? ` · ${t("attendance.offline")}` : ""}
                      </TableCell>
                      <TableCell>
                        {p.distance_m !== null ? `${Math.round(p.distance_m)} m` : ""}
                        {p.accuracy_m !== null ? ` (±${Math.round(p.accuracy_m)} m)` : ""}
                      </TableCell>
                      <TableCell>
                        {(p.anomaly_code ?? "")
                          .split(",")
                          .filter(Boolean)
                          .map((c) => t(`attendance.anomalyCodes.${c}`, { defaultValue: c }))
                          .join(", ")}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
            {d.punches.some((p) => p.lat !== null) || d.site ? (
              <PunchMap
                sites={d.site ? [d.site] : []}
                points={d.punches.map((p) => ({
                  id: p.id,
                  lat: p.lat,
                  lng: p.lng,
                  kind: p.punch_type,
                  faded: p.removed,
                  label: `${p.punch_type} ${frDateTime(p.event_time)}`,
                }))}
              />
            ) : null}

            <Divider />
            <Typography variant="subtitle2">{t("attendance.corrections")}</Typography>
            {d.corrections.length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                {t("attendance.noCorrections")}
              </Typography>
            ) : (
              <Stack gap={1}>
                {d.corrections.map((c) => (
                  <Box key={c.id} sx={{ border: 1, borderColor: "divider", borderRadius: 1, p: 1 }}>
                    <Stack direction="row" gap={1} alignItems="center" flexWrap="wrap">
                      <Typography variant="body2" fontWeight={600}>
                        {t(`correction.actions.${c.action}`)}
                      </Typography>
                      <Typography variant="body2">{correctionSummary(c, t)}</Typography>
                      {c.status === "PENDING_HR" ? (
                        <Chip size="small" color="warning" label={t("attendance.pendingHr")} />
                      ) : null}
                      {c.status === "REJECTED" ? (
                        <Chip size="small" label={t("attendance.rejected")} />
                      ) : null}
                      {c.reverted ? <Chip size="small" label={t("attendance.reverted")} /> : null}
                      <Box sx={{ flex: 1 }} />
                      {isHr && !d.locked && c.status === "ACTIVE" && !c.reverted ? (
                        <Button size="small" onClick={() => setReverting(c)}>
                          {t("attendance.revert")}
                        </Button>
                      ) : null}
                      {isHr && !d.locked && c.status === "PENDING_HR" ? (
                        <>
                          <Button size="small" onClick={() => confirm.mutate(c.id)}>
                            {t("attendance.confirm")}
                          </Button>
                          <Button size="small" color="error" onClick={() => setRejecting(c)}>
                            {t("attendance.reject")}
                          </Button>
                        </>
                      ) : null}
                    </Stack>
                    <Typography variant="caption" color="text.secondary">
                      {c.user_name} · {frDateTime(c.created_at)} · {c.reason}
                    </Typography>
                  </Box>
                ))}
              </Stack>
            )}

            {d.validations.length > 0 ? (
              <>
                <Divider />
                <Typography variant="subtitle2">{t("attendance.validations")}</Typography>
                {d.validations.map((v) => (
                  <Typography key={v.id} variant="body2">
                    {t(v.level === 1 ? "validation.level1" : "validation.level2")} ·{" "}
                    {t(`validation.decisions.${v.decision}`)} {formatMinutes(v.minutes)} /{" "}
                    {formatMinutes(v.candidate_min)} · {v.user_name}
                    {v.comment ? ` · « ${v.comment} »` : ""}
                  </Typography>
                ))}
              </>
            ) : null}

            <Accordion disableGutters variant="outlined">
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography variant="subtitle2">
                  {t("attendance.audit")} ({d.audit.length})
                </Typography>
              </AccordionSummary>
              <AccordionDetails>
                {d.audit.map((a) => (
                  <Typography key={a.id} variant="caption" component="div" sx={{ mb: 0.5 }}>
                    {frDateTime(a.at)} · {a.user_name ?? "système"} · {a.action}
                    {a.reason ? ` · ${a.reason}` : ""}
                  </Typography>
                ))}
              </AccordionDetails>
            </Accordion>

            {correcting ? (
              <CorrectionDialog
                open
                day={d}
                preset={correcting}
                sites={sites.data ?? []}
                managerMode={!isHr}
                onClose={() => setCorrecting(null)}
                onDone={(day) => {
                  notify(t("attendance.corrected"));
                  setCorrecting(null);
                  refresh(day);
                }}
              />
            ) : null}
            <ReasonDialog
              open={reverting !== null}
              title={t("attendance.revertTitle")}
              busy={revert.isPending}
              error={revert.error}
              onClose={() => setReverting(null)}
              onSubmit={(reason) => reverting && revert.mutate({ id: reverting.id, reason })}
            />
            <ReasonDialog
              open={rejecting !== null}
              title={t("attendance.rejectTitle")}
              busy={reject.isPending}
              error={reject.error}
              onClose={() => setRejecting(null)}
              onSubmit={(reason) => rejecting && reject.mutate({ id: rejecting.id, reason })}
            />
          </Stack>
        ) : null}
      </Box>
    </Drawer>
  );
}
