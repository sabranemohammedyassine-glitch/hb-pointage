import { Alert, TextField } from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { FormDialog } from "../../components/FormDialog";
import { formatMinutes } from "../planning/api";
import { frDate } from "../attendance/time";
import {
  decide,
  type Decision,
  type DecisionForm,
  decisionErrors,
  type ValidationRow,
} from "./api";

interface Props {
  row: ValidationRow | null;
  decision: Decision;
  level: 1 | 2;
  onClose: () => void;
  onDone: () => void;
}

/** Approve, adjust or reject a day's overtime (FR-VAL-02/03, DE-WEB-09). */
export function DecisionDialog({ row, decision, level, onClose, onDone }: Props) {
  const { t } = useTranslation();
  const [form, setForm] = useState<DecisionForm>({ decision, minutes: "", comment: "" });
  const [touched, setTouched] = useState(false);
  const candidate = row?.day.ot_candidate_min ?? 0;
  const manager = row?.manager_decision ?? null;
  useEffect(() => {
    const suggested = manager && manager.decision !== "REJECT" ? manager.minutes : candidate;
    setForm({ decision, minutes: String(suggested), comment: "" });
    setTouched(false);
  }, [row, decision, candidate, manager]);

  // HR not following the manager (or skipping it) must give a reason (FR-VAL-03).
  const minutes =
    decision === "REJECT"
      ? 0
      : decision === "ADJUST"
        ? Number(form.minutes)
        : manager && manager.decision !== "REJECT"
          ? manager.minutes
          : candidate;
  const override =
    level === 2 &&
    (row?.validation_levels ?? 1) === 2 &&
    !(
      manager &&
      (manager.decision === "REJECT") === (decision === "REJECT") &&
      manager.minutes === minutes
    );
  const errors = touched ? decisionErrors(form, candidate, override) : {};
  const save = useMutation({
    mutationFn: () =>
      decide(row?.day.id as number, {
        decision,
        minutes: decision === "ADJUST" ? Number(form.minutes) : undefined,
        comment: form.comment.trim() || undefined,
      }),
    onSuccess: onDone,
  });
  const commentRequired = decision !== "APPROVE" || override;

  return (
    <FormDialog
      open={row !== null}
      title={t("validation.decisionTitle", {
        action: t(`validation.${decision.toLowerCase()}`),
        name: row?.day.employee_name ?? "",
        date: frDate(row?.day.work_date),
      })}
      onClose={onClose}
      busy={save.isPending}
      error={save.error}
      submitLabel={t(`validation.${decision.toLowerCase()}`)}
      onSubmit={() => {
        setTouched(true);
        if (Object.keys(decisionErrors(form, candidate, override)).length === 0) save.mutate();
      }}
    >
      <Alert severity="info">
        {t("validation.candidate")} : {formatMinutes(candidate)}
        {manager
          ? ` · ${t("validation.managerDecision")} : ${t(`validation.decisions.${manager.decision}`)} ${formatMinutes(manager.minutes)}`
          : ""}
      </Alert>
      {override && level === 2 ? (
        <Alert severity="warning">{t("validation.override")}</Alert>
      ) : null}
      {decision === "ADJUST" ? (
        <TextField
          type="number"
          label={t("common.minutes")}
          value={form.minutes}
          onChange={(e) => setForm((f) => ({ ...f, minutes: e.target.value }))}
          slotProps={{ htmlInput: { min: 0, max: candidate } }}
          error={!!errors.minutes}
          helperText={
            errors.minutes ? t(errors.minutes) : t("validation.minutesHelp", { max: candidate })
          }
        />
      ) : null}
      <TextField
        multiline
        minRows={2}
        required={commentRequired}
        label={t(commentRequired ? "validation.commentRequired" : "validation.commentOptional")}
        value={form.comment}
        onChange={(e) => setForm((f) => ({ ...f, comment: e.target.value }))}
        error={!!errors.comment}
        helperText={errors.comment ? t(errors.comment) : undefined}
      />
    </FormDialog>
  );
}
