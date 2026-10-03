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
import { ActiveToggle } from "../../components/ActiveToggle";
import { errorMessage, fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { HistoryTab } from "../attendance/HistoryTab";
import {
  allActiveSites,
  createAssignment,
  endAssignment,
  getEmployee,
  keys,
  listAssignments,
  resetCredentials,
  setEmployeeActive,
  todayIso,
  updateEmployee,
  type Assignment,
  type Employee,
} from "./api";
import { CredentialsDialog } from "./CredentialsDialog";
import {
  EMPTY_EMPLOYEE,
  employeeBody,
  EmployeeFields,
  type EmployeeFieldsState,
} from "./EmployeeFields";

function toFields(e: Employee): EmployeeFieldsState {
  return {
    ...EMPTY_EMPLOYEE,
    matricule: e.matricule,
    last_name: e.last_name,
    first_name: e.first_name,
    job_title: e.job_title ?? "",
    department: e.department ?? "",
    hire_date: e.hire_date ?? "",
    email: e.email ?? "",
    phone: e.phone ?? "",
    mobile_login: e.mobile_login ?? "",
  };
}

export function EmployeeDetailPage() {
  const { t } = useTranslation();
  const id = Number(useParams().employeeId);
  const [tab, setTab] = useState(0);
  const employee = useQuery({ queryKey: keys.employee(id), queryFn: () => getEmployee(id) });

  if (employee.isPending) return <CircularProgress />;
  if (employee.error) return <Alert severity="error">{errorMessage(employee.error, t)}</Alert>;
  const e = employee.data;

  return (
    <>
      <Button component={RouterLink} to="/employees" startIcon={<ArrowBackIcon />} sx={{ mb: 1 }}>
        {t("employee.back")}
      </Button>
      <Stack direction="row" alignItems="center" gap={2} flexWrap="wrap" sx={{ mb: 2 }}>
        <Typography variant="h5" component="h1">
          {e.last_name} {e.first_name}
        </Typography>
        <Chip label={e.matricule} size="small" />
        <ActiveChip active={e.active} />
      </Stack>
      <Tabs
        value={tab}
        onChange={(_ev, v: number) => setTab(v)}
        sx={{ mb: 2 }}
        variant="scrollable"
        allowScrollButtonsMobile
      >
        <Tab label={t("employee.tabs.info")} />
        <Tab label={t("employee.tabs.assignments")} />
        <Tab label={t("employee.tabs.access")} />
        <Tab label={t("attendance.history")} />
      </Tabs>
      {tab === 0 ? <InfoTab employee={e} /> : null}
      {tab === 1 ? <AssignmentsTab employee={e} /> : null}
      {tab === 2 ? <AccessTab employee={e} /> : null}
      {tab === 3 ? <HistoryTab employeeId={e.id} /> : null}
    </>
  );
}

function InfoTab({ employee }: { employee: Employee }) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const qc = useQueryClient();
  const notify = useNotify();
  const [form, setForm] = useState(() => toFields(employee));
  useEffect(() => setForm(toFields(employee)), [employee]);

  const save = useMutation({
    mutationFn: () => updateEmployee(employee.id, employeeBody(form)),
    onSuccess: (updated) => {
      qc.setQueryData(keys.employee(employee.id), updated);
      void qc.invalidateQueries({ queryKey: keys.employees, exact: false });
      notify(t("common.saved"));
    },
  });

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Box
        component="form"
        noValidate
        onSubmit={(ev) => {
          ev.preventDefault();
          save.mutate();
        }}
      >
        <Stack spacing={2}>
          {save.error ? <Alert severity="error">{errorMessage(save.error, t)}</Alert> : null}
          <EmployeeFields
            value={form}
            onChange={setForm}
            errors={fieldErrors(save.error)}
            disabled={!canWrite}
          />
          <Typography variant="body2" color="text.secondary">
            {t("employee.principalSite")} : {employee.principal_site?.name ?? t("common.none")}
          </Typography>
          {canWrite ? (
            <Stack direction="row" gap={1} justifyContent="flex-end">
              <ActiveToggle
                name={`${employee.last_name} ${employee.first_name}`}
                active={employee.active}
                onToggle={(a) => setEmployeeActive(employee.id, a)}
                onDone={() => void qc.invalidateQueries({ queryKey: keys.employees })}
              />
              <Button type="submit" variant="contained" disabled={save.isPending}>
                {t("common.save")}
              </Button>
            </Stack>
          ) : null}
        </Stack>
      </Box>
    </Paper>
  );
}

function AssignmentsTab({ employee }: { employee: Employee }) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const qc = useQueryClient();
  const notify = useNotify();
  const [adding, setAdding] = useState(false);
  const [ending, setEnding] = useState<Assignment | null>(null);
  const [endDate, setEndDate] = useState(todayIso());
  const [form, setForm] = useState({
    site_id: "" as number | "",
    kind: "TEMPORARY" as "PRINCIPAL" | "TEMPORARY",
    valid_from: todayIso(),
    valid_to: "",
  });

  const assignments = useQuery({
    queryKey: keys.assignments(employee.id),
    queryFn: () => listAssignments(employee.id),
  });
  const sites = useQuery({
    queryKey: [...keys.sites, "options", employee.company_id],
    queryFn: () => allActiveSites(employee.company_id),
    enabled: canWrite,
  });
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: keys.employee(employee.id) });
    void qc.invalidateQueries({ queryKey: keys.employees });
  };

  const add = useMutation({
    mutationFn: () =>
      createAssignment(employee.id, {
        site_id: form.site_id === "" ? 0 : form.site_id,
        kind: form.kind,
        valid_from: form.valid_from,
        valid_to: form.valid_to || null,
      }),
    onSuccess: () => {
      setAdding(false);
      notify(t("common.saved"));
      refresh();
    },
  });
  const end = useMutation({
    mutationFn: () => endAssignment(employee.id, (ending as Assignment).id, endDate),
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
          {t("assignment.help")}
        </Typography>
        {canWrite ? (
          <Button
            variant="outlined"
            startIcon={<AddIcon />}
            onClick={() => {
              add.reset();
              setAdding(true);
            }}
          >
            {t("assignment.new")}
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
                <TableCell>{t("assignment.site")}</TableCell>
                <TableCell>{t("assignment.kind")}</TableCell>
                <TableCell>{t("assignment.from")}</TableCell>
                <TableCell>{t("assignment.to")}</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {(assignments.data ?? []).map((a) => (
                <TableRow key={a.id}>
                  <TableCell>{a.site_name}</TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={t(`assignment.kinds.${a.kind}`)}
                      color={a.kind === "PRINCIPAL" ? "primary" : "default"}
                    />
                  </TableCell>
                  <TableCell>{a.valid_from}</TableCell>
                  <TableCell>{a.valid_to ?? t("assignment.openEnded")}</TableCell>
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
        title={t("assignment.new")}
        onClose={() => setAdding(false)}
        onSubmit={() => add.mutate()}
        busy={add.isPending}
        error={add.error}
        submitLabel={t("common.create")}
      >
        <TextField
          select
          required
          label={t("assignment.site")}
          value={form.site_id}
          onChange={(e) => setForm({ ...form, site_id: Number(e.target.value) })}
        >
          {(sites.data ?? []).map((s) => (
            <MenuItem key={s.id} value={s.id}>
              {s.name}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          label={t("assignment.kind")}
          value={form.kind}
          onChange={(e) => setForm({ ...form, kind: e.target.value as typeof form.kind })}
        >
          <MenuItem value="PRINCIPAL">{t("assignment.kinds.PRINCIPAL")}</MenuItem>
          <MenuItem value="TEMPORARY">{t("assignment.kinds.TEMPORARY")}</MenuItem>
        </TextField>
        <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
          <TextField
            fullWidth
            required
            type="date"
            label={t("assignment.from")}
            value={form.valid_from}
            slotProps={{ inputLabel: { shrink: true } }}
            onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
          />
          <TextField
            fullWidth
            type="date"
            label={t("assignment.to")}
            value={form.valid_to}
            slotProps={{ inputLabel: { shrink: true } }}
            helperText={t("assignment.openEnded")}
            onChange={(e) => setForm({ ...form, valid_to: e.target.value })}
          />
        </Stack>
      </FormDialog>

      <FormDialog
        open={!!ending}
        title={t("assignment.endTitle")}
        maxWidth="xs"
        onClose={() => setEnding(null)}
        onSubmit={() => end.mutate()}
        busy={end.isPending}
        error={end.error}
      >
        <Typography>{ending?.site_name}</Typography>
        <TextField
          required
          type="date"
          label={t("assignment.to")}
          value={endDate}
          slotProps={{ inputLabel: { shrink: true } }}
          onChange={(e) => setEndDate(e.target.value)}
        />
      </FormDialog>
    </Paper>
  );
}

function AccessTab({ employee }: { employee: Employee }) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canReset = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const [login, setLogin] = useState(employee.mobile_login ?? "");
  const [credentials, setCredentials] = useState<{ mobile_login: string; pin: string } | null>(
    null,
  );
  const reset = useMutation({
    mutationFn: () => resetCredentials(employee.id, { mobile_login: login || null }),
    onSuccess: (c) => {
      setCredentials(c);
      void qc.invalidateQueries({ queryKey: keys.employee(employee.id) });
    },
  });

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack spacing={2} sx={{ maxWidth: 480 }}>
        <Typography>
          {t("employee.mobileLogin")} : <strong>{employee.mobile_login ?? t("common.none")}</strong>
        </Typography>
        <Typography>
          {t("employee.hasPin")} : {employee.has_pin ? t("common.yes") : t("common.no")}
        </Typography>
        {canReset ? (
          <>
            {reset.error ? <Alert severity="error">{errorMessage(reset.error, t)}</Alert> : null}
            {!employee.mobile_login ? (
              <TextField
                label={t("employee.mobileLogin")}
                value={login}
                onChange={(e) => setLogin(e.target.value)}
              />
            ) : null}
            <Typography variant="body2" color="text.secondary">
              {t("employee.resetHelp")}
            </Typography>
            <Box>
              <Button
                variant="outlined"
                color="warning"
                disabled={reset.isPending}
                onClick={() => reset.mutate()}
              >
                {t("employee.resetCredentials")}
              </Button>
            </Box>
          </>
        ) : null}
      </Stack>
      <CredentialsDialog credentials={credentials} onClose={() => setCredentials(null)} />
    </Paper>
  );
}
