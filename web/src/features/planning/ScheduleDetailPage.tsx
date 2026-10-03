import AddIcon from "@mui/icons-material/Add";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  MenuItem,
  Paper,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Typography,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link as RouterLink, useParams } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { errorMessage } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { allActiveEmployees, allActiveSites, allActiveTeams, todayIso } from "../org/api";
import {
  addDays,
  createScheduleAssignment,
  endScheduleAssignment,
  formatMinutes,
  formatTime,
  getSchedule,
  keys,
  listScheduleAssignments,
  replaceScheduleDays,
  resolveSchedule,
  TARGET_TYPES,
  type Schedule,
  type ScheduleAssignment,
  type TargetType,
} from "./api";
import { daysBody, rowsFor, ScheduleDaysForm, validateRows, type DayRow } from "./ScheduleDaysForm";

/** DE-WEB-04: a schedule's day grid, its assignments and a resolved preview. */
export function ScheduleDetailPage() {
  const { t } = useTranslation();
  const id = Number(useParams().scheduleId);
  const [tab, setTab] = useState(0);
  const schedule = useQuery({ queryKey: keys.schedule(id), queryFn: () => getSchedule(id) });

  if (schedule.isPending) return <CircularProgress />;
  if (schedule.error) return <Alert severity="error">{errorMessage(schedule.error, t)}</Alert>;
  const s = schedule.data;

  return (
    <Stack gap={2}>
      <Box>
        <Button component={RouterLink} to="/schedules" startIcon={<ArrowBackIcon />}>
          {t("schedule.title")}
        </Button>
      </Box>
      <Stack direction="row" alignItems="center" gap={1} flexWrap="wrap">
        <Typography variant="h5" component="h1">
          {s.name}
        </Typography>
        <Chip size="small" label={t(`schedule.types.${s.schedule_type}`)} />
        <Chip size="small" variant="outlined" label={`v${s.version}`} />
        <ActiveChip active={s.active} />
      </Stack>
      <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} variant="scrollable">
        <Tab label={t("schedule.tabs.days")} />
        <Tab label={t("schedule.tabs.assignments")} />
        <Tab label={t("schedule.tabs.preview")} />
      </Tabs>
      {tab === 0 ? <DaysTab schedule={s} /> : null}
      {tab === 1 ? <AssignmentsTab schedule={s} /> : null}
      {tab === 2 ? <PreviewTab schedule={s} /> : null}
    </Stack>
  );
}

function DaysTab({ schedule }: { schedule: Schedule }) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [rows, setRows] = useState<DayRow[]>(() => rowsFor(schedule));
  const [confirming, setConfirming] = useState(false);
  const errors = validateRows(schedule.schedule_type, rows);
  useEffect(() => setRows(rowsFor(schedule)), [schedule]);

  const save = useMutation({
    mutationFn: () => replaceScheduleDays(schedule.id, daysBody(schedule.schedule_type, rows)),
    onSuccess: (updated) => {
      setConfirming(false);
      qc.setQueryData(keys.schedule(schedule.id), updated);
      void qc.invalidateQueries({ queryKey: keys.schedules });
      notify(t("schedule.daysSaved", { version: updated.version }));
    },
  });

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {t(`schedule.typeHelp.${schedule.schedule_type}`)}
      </Typography>
      <ScheduleDaysForm
        type={schedule.schedule_type}
        rows={rows}
        onChange={setRows}
        errors={errors}
        disabled={!canWrite}
      />
      {canWrite ? (
        <Stack direction="row" justifyContent="flex-end" sx={{ mt: 2 }}>
          <Button
            variant="contained"
            disabled={Object.keys(errors).length > 0}
            onClick={() => {
              save.reset();
              setConfirming(true);
            }}
          >
            {t("common.save")}
          </Button>
        </Stack>
      ) : null}
      <FormDialog
        open={confirming}
        maxWidth="xs"
        title={t("schedule.confirmTitle")}
        onClose={() => setConfirming(false)}
        onSubmit={() => save.mutate()}
        submitLabel={t("common.confirm")}
        busy={save.isPending}
        error={save.error}
      >
        <Typography>{t("schedule.confirmRecalc")}</Typography>
      </FormDialog>
    </Paper>
  );
}

const EMPTY_ASSIGNMENT = {
  target_type: "EMPLOYEE" as TargetType,
  target_id: "" as number | "",
  valid_from: todayIso(),
  valid_to: "",
  rotation_anchor: "",
};

function AssignmentsTab({ schedule }: { schedule: Schedule }) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_ASSIGNMENT);
  const [ending, setEnding] = useState<ScheduleAssignment | null>(null);
  const [endDate, setEndDate] = useState(todayIso());

  const assignments = useQuery({
    queryKey: keys.assignments(schedule.id),
    queryFn: () => listScheduleAssignments({ page: 1, size: 200, schedule_id: schedule.id }),
  });
  const targets = useQuery({
    queryKey: ["targets", form.target_type, schedule.company_id],
    queryFn: async (): Promise<{ id: number; label: string }[]> => {
      if (form.target_type === "EMPLOYEE")
        return (await allActiveEmployees(schedule.company_id)).map((e) => ({
          id: e.id,
          label: `${e.matricule} — ${e.last_name} ${e.first_name}`,
        }));
      const groups =
        form.target_type === "TEAM"
          ? await allActiveTeams(schedule.company_id)
          : await allActiveSites(schedule.company_id);
      return groups.map((g) => ({ id: g.id, label: g.name }));
    },
    enabled: canWrite && adding,
  });
  const refresh = () => void qc.invalidateQueries({ queryKey: keys.assignments(schedule.id) });

  const add = useMutation({
    mutationFn: () =>
      createScheduleAssignment({
        schedule_id: schedule.id,
        target_type: form.target_type,
        target_id: form.target_id === "" ? 0 : form.target_id,
        valid_from: form.valid_from,
        valid_to: form.valid_to || null,
        rotation_anchor: form.rotation_anchor || null,
      }),
    onSuccess: () => {
      setAdding(false);
      notify(t("common.saved"));
      refresh();
    },
  });
  const end = useMutation({
    mutationFn: () => endScheduleAssignment((ending as ScheduleAssignment).id, endDate),
    onSuccess: () => {
      setEnding(null);
      notify(t("common.saved"));
      refresh();
    },
  });

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack
        direction="row"
        justifyContent="space-between"
        alignItems="center"
        gap={2}
        flexWrap="wrap"
        sx={{ mb: 2 }}
      >
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 640 }}>
          {t("scheduleAssignment.help")}
        </Typography>
        {canWrite ? (
          <Button
            variant="outlined"
            startIcon={<AddIcon />}
            onClick={() => {
              add.reset();
              setForm(EMPTY_ASSIGNMENT);
              setAdding(true);
            }}
          >
            {t("scheduleAssignment.new")}
          </Button>
        ) : null}
      </Stack>
      {assignments.error ? (
        <Alert severity="error">{errorMessage(assignments.error, t)}</Alert>
      ) : (
        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t("scheduleAssignment.targetType")}</TableCell>
                <TableCell>{t("scheduleAssignment.target")}</TableCell>
                <TableCell>{t("assignment.from")}</TableCell>
                <TableCell>{t("assignment.to")}</TableCell>
                {schedule.schedule_type === "SHIFT" ? (
                  <TableCell>{t("scheduleAssignment.rotationAnchor")}</TableCell>
                ) : null}
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {(assignments.data?.items ?? []).map((a) => (
                <TableRow key={a.id}>
                  <TableCell>
                    <Chip size="small" label={t(`scheduleAssignment.targets.${a.target_type}`)} />
                  </TableCell>
                  <TableCell>{a.target_name}</TableCell>
                  <TableCell>{a.valid_from}</TableCell>
                  <TableCell>{a.valid_to ?? t("assignment.openEnded")}</TableCell>
                  {schedule.schedule_type === "SHIFT" ? (
                    <TableCell>{a.rotation_anchor}</TableCell>
                  ) : null}
                  <TableCell align="right">
                    {canWrite && !a.valid_to ? (
                      <Button
                        size="small"
                        onClick={() => {
                          end.reset();
                          setEndDate(todayIso());
                          setEnding(a);
                        }}
                      >
                        {t("assignment.end")}
                      </Button>
                    ) : null}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      )}

      <FormDialog
        open={adding}
        title={t("scheduleAssignment.new")}
        onClose={() => setAdding(false)}
        onSubmit={() => add.mutate()}
        busy={add.isPending}
        error={add.error}
      >
        <TextField
          select
          required
          label={t("scheduleAssignment.targetType")}
          value={form.target_type}
          onChange={(e) =>
            setForm({ ...form, target_type: e.target.value as TargetType, target_id: "" })
          }
          helperText={t("scheduleAssignment.precedence")}
        >
          {TARGET_TYPES.map((tt) => (
            <MenuItem key={tt} value={tt}>
              {t(`scheduleAssignment.targets.${tt}`)}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          required
          label={t("scheduleAssignment.target")}
          value={form.target_id}
          onChange={(e) => setForm({ ...form, target_id: Number(e.target.value) })}
        >
          {(targets.data ?? []).map((o) => (
            <MenuItem key={o.id} value={o.id}>
              {o.label}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          required
          type="date"
          label={t("assignment.from")}
          value={form.valid_from}
          onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          type="date"
          label={t("assignment.to")}
          value={form.valid_to}
          onChange={(e) => setForm({ ...form, valid_to: e.target.value })}
          helperText={t("scheduleAssignment.toHelp")}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        {schedule.schedule_type === "SHIFT" ? (
          <TextField
            type="date"
            label={t("scheduleAssignment.rotationAnchor")}
            value={form.rotation_anchor}
            onChange={(e) => setForm({ ...form, rotation_anchor: e.target.value })}
            helperText={t("scheduleAssignment.rotationAnchorHelp")}
            slotProps={{ inputLabel: { shrink: true } }}
          />
        ) : null}
      </FormDialog>

      <FormDialog
        open={ending !== null}
        maxWidth="xs"
        title={t("assignment.end")}
        onClose={() => setEnding(null)}
        onSubmit={() => end.mutate()}
        busy={end.isPending}
        error={end.error}
      >
        <TextField
          required
          type="date"
          label={t("assignment.to")}
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          slotProps={{ inputLabel: { shrink: true } }}
        />
      </FormDialog>
    </Paper>
  );
}

function PreviewTab({ schedule }: { schedule: Schedule }) {
  const { t } = useTranslation();
  const [employeeId, setEmployeeId] = useState<number | "">("");
  const [from, setFrom] = useState(todayIso());
  const to = addDays(from, 13);
  const employees = useQuery({
    queryKey: ["employees", "options", schedule.company_id],
    queryFn: () => allActiveEmployees(schedule.company_id),
  });
  const preview = useQuery({
    queryKey: [...keys.resolve, employeeId, from],
    queryFn: () =>
      resolveSchedule({ employee_id: employeeId as number, date_from: from, date_to: to }),
    enabled: employeeId !== "",
  });

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {t("resolve.help")}
      </Typography>
      <Stack direction="row" gap={2} flexWrap="wrap" sx={{ mb: 2 }}>
        <TextField
          select
          size="small"
          label={t("resolve.employee")}
          value={employeeId}
          onChange={(e) => setEmployeeId(Number(e.target.value))}
          sx={{ minWidth: 260 }}
        >
          {(employees.data ?? []).map((e) => (
            <MenuItem key={e.id} value={e.id}>
              {e.matricule} — {e.last_name} {e.first_name}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          size="small"
          type="date"
          label={t("resolve.from")}
          value={from}
          onChange={(e) => setFrom(e.target.value)}
          slotProps={{ inputLabel: { shrink: true } }}
        />
      </Stack>
      {preview.error ? <Alert severity="error">{errorMessage(preview.error, t)}</Alert> : null}
      {preview.data ? (
        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t("resolve.day")}</TableCell>
                <TableCell>{t("resolve.kind")}</TableCell>
                <TableCell>{t("resolve.source")}</TableCell>
                <TableCell>{t("resolve.schedule")}</TableCell>
                <TableCell>{t("resolve.hours")}</TableCell>
                <TableCell>{t("resolve.target")}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {preview.data.map((d) => (
                <TableRow key={d.day} selected={d.schedule_id === schedule.id}>
                  <TableCell sx={{ whiteSpace: "nowrap" }}>
                    {new Date(`${d.day}T12:00:00Z`).toLocaleDateString("fr-FR", {
                      weekday: "short",
                      day: "2-digit",
                      month: "2-digit",
                    })}
                  </TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={t(`resolve.kinds.${d.kind}`)}
                      color={d.kind === "WORKING" ? "primary" : "default"}
                    />
                    {d.label ? ` ${d.label}` : null}
                  </TableCell>
                  <TableCell>{d.source ? t(`resolve.sources.${d.source}`) : ""}</TableCell>
                  <TableCell>{d.schedule_name ?? ""}</TableCell>
                  <TableCell>
                    {d.expected_in
                      ? `${formatTime(d.expected_in)}–${formatTime(d.expected_out)}`
                      : ""}
                  </TableCell>
                  <TableCell>{d.target_minutes ? formatMinutes(d.target_minutes) : ""}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      ) : null}
    </Paper>
  );
}
