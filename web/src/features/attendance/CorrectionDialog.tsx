import { Alert, MenuItem, TextField } from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { FormDialog } from "../../components/FormDialog";
import { ABSENCE_TYPES, type AbsenceType } from "../planning/api";
import { type CorrectionAction, type CorrectionIn, createCorrection, type DayDetail } from "./api";
import { frDateTime, localInput, zonedIso } from "./time";

export const ACTIONS: CorrectionAction[] = [
  "ADD_PUNCH",
  "ADJUST_TIME",
  "NEUTRALIZE",
  "CHANGE_SITE",
  "MARK_ABSENCE",
  "DISMISS_ANOMALY",
];

export interface CorrectionForm {
  action: CorrectionAction;
  punch_id: string;
  anomaly_id: string;
  time: string; // datetime-local, site time
  punch_type: "" | "IN" | "OUT";
  site_id: string;
  absence_type: AbsenceType;
  reason: string;
}

type Field = "punch_id" | "anomaly_id" | "time" | "punch_type" | "site_id" | "reason";

/** Fields each action needs, as the API checks them (FR-ANO-03). */
export function correctionErrors(form: CorrectionForm): Partial<Record<Field, string>> {
  const errors: Partial<Record<Field, string>> = {};
  const needs: Record<CorrectionAction, Field[]> = {
    ADD_PUNCH: ["time", "punch_type"],
    ADJUST_TIME: ["punch_id", "time"],
    NEUTRALIZE: ["punch_id"],
    CHANGE_SITE: ["site_id"],
    MARK_ABSENCE: [],
    DISMISS_ANOMALY: ["anomaly_id"],
  };
  const messages: Record<Exclude<Field, "reason">, string> = {
    punch_id: "correction.errors.punch",
    anomaly_id: "correction.errors.anomaly",
    time: "correction.errors.time",
    punch_type: "correction.errors.type",
    site_id: "correction.errors.site",
  };
  for (const field of needs[form.action]) {
    if (!form[field]) errors[field] = messages[field as Exclude<Field, "reason">];
  }
  if (form.reason.trim().length < 3) errors.reason = "correction.errors.reason";
  return errors;
}

export function correctionBody(form: CorrectionForm): CorrectionIn {
  const body: CorrectionIn = { action: form.action, reason: form.reason.trim() };
  if (form.action === "ADD_PUNCH" || form.action === "ADJUST_TIME") {
    body.event_time = zonedIso(form.time);
  }
  if (form.action === "ADD_PUNCH" && form.punch_type) body.punch_type = form.punch_type;
  if (form.action === "ADJUST_TIME" || form.action === "NEUTRALIZE") {
    body.punch_id = Number(form.punch_id);
  }
  if (form.action === "CHANGE_SITE") body.site_id = Number(form.site_id);
  if (form.action === "MARK_ABSENCE") body.absence_type = form.absence_type;
  if (form.action === "DISMISS_ANOMALY") body.anomaly_id = Number(form.anomaly_id);
  return body;
}

function initial(day: DayDetail, preset?: Partial<CorrectionForm>): CorrectionForm {
  const missingIn = day.anomalies.some((a) => a.code === "MISSING_IN");
  const punchType = missingIn ? "IN" : "OUT";
  const expected = punchType === "IN" ? day.expected_in : day.expected_out;
  return {
    action: "ADD_PUNCH",
    punch_id: "",
    anomaly_id: "",
    time: expected ? localInput(expected) : `${day.work_date}T08:00`,
    punch_type: punchType,
    site_id: day.site_id ? String(day.site_id) : "",
    absence_type: "OTHER",
    reason: "",
    ...preset,
  };
}

interface Props {
  open: boolean;
  day: DayDetail;
  sites: { id: number; name: string }[];
  managerMode: boolean;
  preset?: Partial<CorrectionForm>;
  onClose: () => void;
  onDone: (day: DayDetail) => void;
}

/** One correction of a day, with its mandatory reason (FR-ANO-03/04, DE-WEB-08). */
export function CorrectionDialog({
  open,
  day,
  sites,
  managerMode,
  preset,
  onClose,
  onDone,
}: Props) {
  const { t } = useTranslation();
  const [form, setForm] = useState<CorrectionForm>(() => initial(day, preset));
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    if (open) {
      setForm(initial(day, preset));
      setTouched(false);
    }
  }, [open, day, preset]);
  const save = useMutation({
    mutationFn: () => createCorrection(day.id, correctionBody(form)),
    onSuccess: onDone,
  });
  const errors = touched ? correctionErrors(form) : {};
  const set = (patch: Partial<CorrectionForm>) => setForm((f) => ({ ...f, ...patch }));
  const err = (field: Field) =>
    errors[field] ? { error: true, helperText: t(errors[field] as string) } : {};
  const punches = day.punches.filter((p) => !p.removed && p.source !== "HR_CORRECTION");
  const openAnomalies = day.all_anomalies.filter((a) => a.status === "OPEN");

  return (
    <FormDialog
      open={open}
      title={t("correction.title")}
      onClose={onClose}
      busy={save.isPending}
      error={save.error}
      onSubmit={() => {
        setTouched(true);
        if (Object.keys(correctionErrors(form)).length === 0) save.mutate();
      }}
    >
      {managerMode ? <Alert severity="info">{t("correction.managerNote")}</Alert> : null}
      <TextField
        select
        label={t("correction.action")}
        value={form.action}
        onChange={(e) => set({ action: e.target.value as CorrectionAction })}
      >
        {ACTIONS.map((a) => (
          <MenuItem key={a} value={a}>
            {t(`correction.actions.${a}`)}
          </MenuItem>
        ))}
      </TextField>

      {form.action === "ADJUST_TIME" || form.action === "NEUTRALIZE" ? (
        <TextField
          select
          label={t("correction.punch")}
          value={form.punch_id}
          onChange={(e) => {
            const p = punches.find((x) => String(x.id) === e.target.value);
            set({
              punch_id: e.target.value,
              time: p ? localInput(p.effective_time ?? p.event_time) : form.time,
            });
          }}
          {...err("punch_id")}
        >
          {punches.map((p) => (
            <MenuItem key={p.id} value={String(p.id)}>
              {t(`correction.${p.effective_type === "IN" ? "in" : "out"}`)} ·{" "}
              {frDateTime(p.effective_time ?? p.event_time)}
            </MenuItem>
          ))}
        </TextField>
      ) : null}

      {form.action === "ADD_PUNCH" ? (
        <TextField
          select
          label={t("correction.type")}
          value={form.punch_type}
          onChange={(e) => set({ punch_type: e.target.value as "IN" | "OUT" })}
          {...err("punch_type")}
        >
          <MenuItem value="IN">{t("correction.in")}</MenuItem>
          <MenuItem value="OUT">{t("correction.out")}</MenuItem>
        </TextField>
      ) : null}

      {form.action === "ADD_PUNCH" || form.action === "ADJUST_TIME" ? (
        <TextField
          type="datetime-local"
          label={t("correction.time")}
          value={form.time}
          onChange={(e) => set({ time: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
          {...err("time")}
        />
      ) : null}

      {form.action === "CHANGE_SITE" ? (
        <TextField
          select
          label={t("correction.site")}
          value={form.site_id}
          onChange={(e) => set({ site_id: e.target.value })}
          {...err("site_id")}
        >
          {sites.map((s) => (
            <MenuItem key={s.id} value={String(s.id)}>
              {s.name}
            </MenuItem>
          ))}
        </TextField>
      ) : null}

      {form.action === "MARK_ABSENCE" ? (
        <TextField
          select
          label={t("correction.absenceType")}
          value={form.absence_type}
          onChange={(e) => set({ absence_type: e.target.value as AbsenceType })}
        >
          {ABSENCE_TYPES.map((a) => (
            <MenuItem key={a} value={a}>
              {t(`absence.types.${a}`, { defaultValue: a })}
            </MenuItem>
          ))}
        </TextField>
      ) : null}

      {form.action === "DISMISS_ANOMALY" ? (
        <TextField
          select
          label={t("correction.anomaly")}
          value={form.anomaly_id}
          onChange={(e) => set({ anomaly_id: e.target.value })}
          {...err("anomaly_id")}
        >
          {openAnomalies.map((a) => (
            <MenuItem key={a.id} value={String(a.id)}>
              {t(`attendance.anomalyCodes.${a.code}`, { defaultValue: a.code })}
            </MenuItem>
          ))}
        </TextField>
      ) : null}

      <TextField
        required
        multiline
        minRows={2}
        label={t("correction.reason")}
        value={form.reason}
        onChange={(e) => set({ reason: e.target.value })}
        {...(errors.reason
          ? { error: true, helperText: t(errors.reason) }
          : { helperText: t("correction.reasonHelp") })}
      />
    </FormDialog>
  );
}
