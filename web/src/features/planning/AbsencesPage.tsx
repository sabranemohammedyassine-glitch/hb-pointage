import AddIcon from "@mui/icons-material/Add";
import {
  Button,
  FormControlLabel,
  MenuItem,
  Stack,
  Switch,
  Tab,
  Tabs,
  TextField,
} from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { allActiveEmployees, todayIso, type Employee } from "../org/api";
import {
  ABSENCE_TYPES,
  createAbsence,
  createException,
  hhmm,
  keys,
  listAbsences,
  listExceptions,
  setAbsenceActive,
  setExceptionActive,
  type Absence,
  type AbsenceType,
  type ScheduleException,
} from "./api";

function useEmployees() {
  return useQuery({ queryKey: ["employees", "options"], queryFn: () => allActiveEmployees() });
}

const nameOf = (employees: Employee[] | undefined, id: number | null) => {
  const e = employees?.find((x) => x.id === id);
  return e ? `${e.last_name} ${e.first_name}` : id ? `#${id}` : "";
};

function EmployeeSelect(props: {
  value: number | "";
  onChange: (id: number | "") => void;
  employees: Employee[] | undefined;
  label: string;
  required?: boolean;
  allowAll?: boolean;
  size?: "small";
}) {
  const { t } = useTranslation();
  return (
    <TextField
      select
      size={props.size}
      required={props.required}
      label={props.label}
      value={props.value}
      onChange={(e) => props.onChange(e.target.value === "" ? "" : Number(e.target.value))}
      sx={{ minWidth: 240 }}
    >
      {props.allowAll ? <MenuItem value="">{t("common.all")}</MenuItem> : null}
      {(props.employees ?? []).map((e) => (
        <MenuItem key={e.id} value={e.id}>
          {e.matricule} — {e.last_name} {e.first_name}
        </MenuItem>
      ))}
    </TextField>
  );
}

/** Filters on the left, actions on the right, above a tab's table. */
function TabToolbar({
  actions,
  children,
}: {
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <Stack
      direction={{ xs: "column", sm: "row" }}
      gap={2}
      alignItems={{ sm: "center" }}
      justifyContent="space-between"
      sx={{ mb: 2 }}
    >
      <Stack direction={{ xs: "column", sm: "row" }} gap={2} alignItems={{ sm: "center" }}>
        {children}
      </Stack>
      <Stack direction="row" gap={1}>
        {actions}
      </Stack>
    </Stack>
  );
}

/** FR-PLN-06 absences and FR-PLN-01 date exceptions. */
export function AbsencesPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState(0);
  return (
    <>
      <PageHeader title={t("absence.title")} />
      <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label={t("absence.tab")} />
        <Tab label={t("exception.tab")} />
      </Tabs>
      {tab === 0 ? <AbsencesTab /> : <ExceptionsTab />}
    </>
  );
}

const EMPTY_ABSENCE = {
  employee_id: "" as number | "",
  absence_type: "LEAVE" as AbsenceType,
  date_from: todayIso(),
  date_to: todayIso(),
  comment: "",
};

function AbsencesTab() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const qc = useQueryClient();
  const notify = useNotify();
  const employees = useEmployees();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [employeeId, setEmployeeId] = useState<number | "">("");
  const [showInactive, setShowInactive] = useState(false);
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_ABSENCE);

  const query = useQuery({
    queryKey: [...keys.absences, pagination, employeeId, showInactive],
    queryFn: () =>
      listAbsences({
        ...pageQuery(pagination),
        employee_id: employeeId || undefined,
        active: showInactive ? undefined : true,
      }),
    placeholderData: keepPreviousData,
  });
  const add = useMutation({
    mutationFn: () =>
      createAbsence({
        employee_id: form.employee_id === "" ? 0 : form.employee_id,
        absence_type: form.absence_type,
        date_from: form.date_from,
        date_to: form.date_to,
        comment: form.comment || null,
      }),
    onSuccess: () => {
      setAdding(false);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.absences });
    },
  });
  const errors = fieldErrors(add.error);

  const columns: GridColDef<Absence>[] = [
    {
      field: "employee_id",
      headerName: t("absence.employee"),
      flex: 2,
      minWidth: 180,
      valueGetter: (_v, row) => nameOf(employees.data, row.employee_id),
    },
    {
      field: "absence_type",
      headerName: t("absence.type"),
      flex: 1,
      minWidth: 130,
      valueGetter: (_v, row) => t(`absence.types.${row.absence_type}`),
    },
    { field: "date_from", headerName: t("absence.from"), width: 120 },
    { field: "date_to", headerName: t("absence.to"), width: 120 },
    { field: "comment", headerName: t("absence.comment"), flex: 2, minWidth: 150 },
    {
      field: "active",
      headerName: t("common.status"),
      width: 110,
      renderCell: (p) => <ActiveChip active={p.row.active} />,
    },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 150,
      sortable: false,
      renderCell: (p) =>
        canWrite ? (
          <ActiveToggle
            name={t(`absence.types.${p.row.absence_type}`)}
            active={p.row.active}
            onToggle={(a) => setAbsenceActive(p.row.id, a)}
            onDone={() => void qc.invalidateQueries({ queryKey: keys.absences })}
          />
        ) : null,
    },
  ];

  return (
    <>
      <TabToolbar
        actions={
          canWrite ? (
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                add.reset();
                setForm(EMPTY_ABSENCE);
                setAdding(true);
              }}
            >
              {t("absence.new")}
            </Button>
          ) : null
        }
      >
        <EmployeeSelect
          size="small"
          allowAll
          label={t("absence.employee")}
          value={employeeId}
          onChange={setEmployeeId}
          employees={employees.data}
        />
        <FormControlLabel
          label={t("common.showInactive")}
          control={
            <Switch checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          }
        />
      </TabToolbar>
      <ResourceTable
        rows={query.data?.items ?? []}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={columns}
        pagination={pagination}
        onPaginationChange={setPagination}
      />
      <FormDialog
        open={adding}
        title={t("absence.new")}
        onClose={() => setAdding(false)}
        onSubmit={() => add.mutate()}
        busy={add.isPending}
        error={add.error}
      >
        <EmployeeSelect
          required
          label={t("absence.employee")}
          value={form.employee_id}
          onChange={(employee_id) => setForm({ ...form, employee_id })}
          employees={employees.data}
        />
        <TextField
          select
          required
          label={t("absence.type")}
          value={form.absence_type}
          onChange={(e) => setForm({ ...form, absence_type: e.target.value as AbsenceType })}
        >
          {ABSENCE_TYPES.map((a) => (
            <MenuItem key={a} value={a}>
              {t(`absence.types.${a}`)}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          required
          type="date"
          label={t("absence.from")}
          value={form.date_from}
          onChange={(e) => setForm({ ...form, date_from: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          required
          type="date"
          label={t("absence.to")}
          value={form.date_to}
          onChange={(e) => setForm({ ...form, date_to: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          label={t("absence.comment")}
          value={form.comment}
          onChange={(e) => setForm({ ...form, comment: e.target.value })}
          error={!!errors.comment}
          helperText={errors.comment}
        />
      </FormDialog>
    </>
  );
}

const EMPTY_EXCEPTION = {
  employee_id: "" as number | "",
  day: todayIso(),
  working: true,
  start_time: "09:00",
  end_time: "17:00",
  break_minutes: "0",
  reason: "",
};

function ExceptionsTab() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const employees = useEmployees();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_EXCEPTION);

  const query = useQuery({
    queryKey: [...keys.exceptions, pagination],
    queryFn: () => listExceptions({ ...pageQuery(pagination), active: true }),
    placeholderData: keepPreviousData,
  });
  const add = useMutation({
    mutationFn: () =>
      createException({
        employee_id: form.employee_id === "" ? 0 : form.employee_id,
        day: form.day,
        working: form.working,
        start_time: form.working ? form.start_time : null,
        end_time: form.working ? form.end_time : null,
        break_minutes: Number(form.break_minutes || 0),
        tol_late_min: 0,
        tol_early_min: 0,
        reason: form.reason || null,
      }),
    onSuccess: () => {
      setAdding(false);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.exceptions });
    },
  });

  const columns: GridColDef<ScheduleException>[] = [
    { field: "day", headerName: t("exception.day"), width: 120 },
    {
      field: "employee_id",
      headerName: t("absence.employee"),
      flex: 2,
      minWidth: 180,
      valueGetter: (_v, row) => nameOf(employees.data, row.employee_id),
    },
    {
      field: "hours",
      headerName: t("exception.hours"),
      flex: 1,
      minWidth: 140,
      sortable: false,
      valueGetter: (_v, row) =>
        row.working ? `${hhmm(row.start_time)}–${hhmm(row.end_time)}` : t("exception.dayOff"),
    },
    { field: "reason", headerName: t("exception.reason"), flex: 2, minWidth: 150 },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 150,
      sortable: false,
      renderCell: (p) =>
        canWrite ? (
          <ActiveToggle
            name={p.row.day}
            active={p.row.active}
            onToggle={(a) => setExceptionActive(p.row.id, a)}
            onDone={() => void qc.invalidateQueries({ queryKey: keys.exceptions })}
          />
        ) : null,
    },
  ];

  return (
    <>
      <TabToolbar
        actions={
          canWrite ? (
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                add.reset();
                setForm(EMPTY_EXCEPTION);
                setAdding(true);
              }}
            >
              {t("exception.new")}
            </Button>
          ) : null
        }
      />
      <ResourceTable
        rows={query.data?.items ?? []}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={columns}
        pagination={pagination}
        onPaginationChange={setPagination}
      />
      <FormDialog
        open={adding}
        title={t("exception.new")}
        onClose={() => setAdding(false)}
        onSubmit={() => add.mutate()}
        busy={add.isPending}
        error={add.error}
      >
        <EmployeeSelect
          required
          label={t("absence.employee")}
          value={form.employee_id}
          onChange={(employee_id) => setForm({ ...form, employee_id })}
          employees={employees.data}
        />
        <TextField
          required
          type="date"
          label={t("exception.day")}
          value={form.day}
          onChange={(e) => setForm({ ...form, day: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <FormControlLabel
          label={t("exception.working")}
          control={
            <Switch
              checked={form.working}
              onChange={(e) => setForm({ ...form, working: e.target.checked })}
            />
          }
        />
        {form.working ? (
          <>
            <TextField
              required
              type="time"
              label={t("schedule.fields.start_time")}
              value={form.start_time}
              onChange={(e) => setForm({ ...form, start_time: e.target.value })}
              slotProps={{ inputLabel: { shrink: true } }}
            />
            <TextField
              required
              type="time"
              label={t("schedule.fields.end_time")}
              value={form.end_time}
              onChange={(e) => setForm({ ...form, end_time: e.target.value })}
              slotProps={{ inputLabel: { shrink: true } }}
            />
            <TextField
              type="number"
              label={t("schedule.fields.break_minutes")}
              value={form.break_minutes}
              onChange={(e) => setForm({ ...form, break_minutes: e.target.value })}
            />
          </>
        ) : null}
        <TextField
          label={t("exception.reason")}
          value={form.reason}
          onChange={(e) => setForm({ ...form, reason: e.target.value })}
        />
      </FormDialog>
    </>
  );
}
