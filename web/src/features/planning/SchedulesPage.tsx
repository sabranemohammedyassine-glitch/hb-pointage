import AddIcon from "@mui/icons-material/Add";
import { Button, FormControlLabel, MenuItem, Switch, TextField } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { CompanyField } from "../org/CompanyField";
import {
  createSchedule,
  hhmm,
  keys,
  listSchedules,
  SCHEDULE_TYPES,
  setScheduleActive,
  type Schedule,
  type ScheduleType,
} from "./api";

const EMPTY = {
  company_id: "" as number | "",
  name: "",
  schedule_type: "FIXED" as ScheduleType,
  rotation_slots: "3",
  rotation_slot_days: "7",
};

/** Short description of the working hours, e.g. "Lun–Ven 08:30–16:30". */
function summary(s: Schedule, t: (k: string) => string): string {
  const working = (s.days ?? []).filter((d) => d.working);
  if (working.length === 0) return t("schedule.noDays");
  const hours = [...new Set(working.map((d) => `${hhmm(d.start_time)}–${hhmm(d.end_time)}`))];
  return hours.join(" / ");
}

/** FR-PLN-01: schedules of the five types. */
export function SchedulesPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const navigate = useNavigate();
  const qc = useQueryClient();
  const notify = useNotify();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [q, setQ] = useState("");
  const [type, setType] = useState<ScheduleType | "">("");
  const [showInactive, setShowInactive] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState(EMPTY);

  const query = useQuery({
    queryKey: [...keys.schedules, pagination, q, type, showInactive],
    queryFn: () =>
      listSchedules({
        ...pageQuery(pagination),
        q,
        schedule_type: type || undefined,
        active: showInactive ? undefined : true,
      }),
    placeholderData: keepPreviousData,
  });

  const create = useMutation({
    mutationFn: () => {
      const shift = form.schedule_type === "SHIFT";
      return createSchedule({
        company_id: form.company_id || null,
        name: form.name,
        schedule_type: form.schedule_type,
        rotation_slots: shift ? Number(form.rotation_slots) : null,
        rotation_slot_days: shift ? Number(form.rotation_slot_days) : null,
        days: [],
      });
    },
    onSuccess: (s) => {
      setCreating(false);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.schedules });
      navigate(`/schedules/${s.id}`);
    },
  });
  const errors = fieldErrors(create.error);

  const columns: GridColDef<Schedule>[] = [
    { field: "name", headerName: t("schedule.name"), flex: 2, minWidth: 180 },
    {
      field: "schedule_type",
      headerName: t("schedule.type"),
      flex: 1,
      minWidth: 140,
      valueGetter: (_v, row) => t(`schedule.types.${row.schedule_type}`),
    },
    {
      field: "hours",
      headerName: t("schedule.hours"),
      flex: 2,
      minWidth: 180,
      sortable: false,
      valueGetter: (_v, row) => summary(row, t),
    },
    { field: "version", headerName: t("schedule.version"), width: 90, type: "number" },
    {
      field: "active",
      headerName: t("common.status"),
      width: 110,
      renderCell: (p) => <ActiveChip active={p.row.active} />,
    },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 220,
      sortable: false,
      renderCell: (p) => (
        <>
          <Button size="small" onClick={() => navigate(`/schedules/${p.row.id}`)}>
            {t("common.details")}
          </Button>
          {canWrite ? (
            <ActiveToggle
              name={p.row.name}
              active={p.row.active}
              onToggle={(a) => setScheduleActive(p.row.id, a)}
              onDone={() => void qc.invalidateQueries({ queryKey: keys.schedules })}
            />
          ) : null}
        </>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title={t("schedule.title")}
        actions={
          canWrite ? (
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                create.reset();
                setForm(EMPTY);
                setCreating(true);
              }}
            >
              {t("schedule.new")}
            </Button>
          ) : null
        }
      >
        <TextField
          size="small"
          label={t("common.search")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <TextField
          select
          size="small"
          label={t("schedule.type")}
          value={type}
          onChange={(e) => setType(e.target.value as ScheduleType | "")}
          sx={{ minWidth: 170 }}
        >
          <MenuItem value="">{t("common.all")}</MenuItem>
          {SCHEDULE_TYPES.map((st) => (
            <MenuItem key={st} value={st}>
              {t(`schedule.types.${st}`)}
            </MenuItem>
          ))}
        </TextField>
        <FormControlLabel
          label={t("common.showInactive")}
          control={
            <Switch checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          }
        />
      </PageHeader>

      <ResourceTable
        rows={query.data?.items ?? []}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={columns}
        pagination={pagination}
        onPaginationChange={setPagination}
        onRowClick={(row) => navigate(`/schedules/${row.id}`)}
      />

      <FormDialog
        open={creating}
        title={t("schedule.new")}
        onClose={() => setCreating(false)}
        onSubmit={() => create.mutate()}
        busy={create.isPending}
        error={create.error}
      >
        <CompanyField
          value={form.company_id}
          onChange={(company_id) => setForm({ ...form, company_id })}
          error={errors.company_id}
        />
        <TextField
          required
          label={t("schedule.name")}
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          error={!!errors.name}
          helperText={errors.name}
        />
        <TextField
          select
          required
          label={t("schedule.type")}
          value={form.schedule_type}
          onChange={(e) => setForm({ ...form, schedule_type: e.target.value as ScheduleType })}
          helperText={t(`schedule.typeHelp.${form.schedule_type}`)}
        >
          {SCHEDULE_TYPES.map((st) => (
            <MenuItem key={st} value={st}>
              {t(`schedule.types.${st}`)}
            </MenuItem>
          ))}
        </TextField>
        {form.schedule_type === "SHIFT" ? (
          <>
            <TextField
              required
              type="number"
              label={t("schedule.rotationSlots")}
              value={form.rotation_slots}
              onChange={(e) => setForm({ ...form, rotation_slots: e.target.value })}
              slotProps={{ htmlInput: { min: 1, max: 366 } }}
            />
            <TextField
              required
              type="number"
              label={t("schedule.rotationSlotDays")}
              value={form.rotation_slot_days}
              onChange={(e) => setForm({ ...form, rotation_slot_days: e.target.value })}
              helperText={t("schedule.rotationHelp")}
              slotProps={{ htmlInput: { min: 1, max: 31 } }}
            />
          </>
        ) : null}
      </FormDialog>
    </>
  );
}
