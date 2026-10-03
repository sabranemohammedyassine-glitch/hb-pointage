import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  FormControlLabel,
  MenuItem,
  Paper,
  Stack,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import Grid from "@mui/material/Grid2";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Schemas } from "../../api/client";
import { useAuth } from "../../auth/useAuth";
import { errorMessage } from "../../components/errors";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { createRuleSet, keys, listRuleSets, updateRuleSet, type RuleSet } from "./api";
import { ruleSetBody, toForm, type RuleSetForm } from "./ruleSetForm";

type Setter = <K extends keyof RuleSetForm>(key: K, value: RuleSetForm[K]) => void;

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Typography variant="subtitle1" component="h2" sx={{ mb: 2, fontWeight: 600 }}>
        {title}
      </Typography>
      <Grid container spacing={2}>
        {children}
      </Grid>
    </Paper>
  );
}

function Choice<K extends keyof RuleSetForm>(props: {
  field: K;
  form: RuleSetForm;
  set: Setter;
  options: readonly (string | number)[];
  prefix: string;
}) {
  const { t } = useTranslation();
  return (
    <Grid size={{ xs: 12, sm: 6, md: 4 }}>
      <TextField
        select
        fullWidth
        label={t(`rules.fields.${String(props.field)}`)}
        value={props.form[props.field] as string | number}
        onChange={(e) => {
          const raw = e.target.value;
          const v = typeof props.options[0] === "number" ? Number(raw) : raw;
          props.set(props.field, v as RuleSetForm[K]);
        }}
      >
        {props.options.map((o) => (
          <MenuItem key={o} value={o}>
            {t(`${props.prefix}.${o}`)}
          </MenuItem>
        ))}
      </TextField>
    </Grid>
  );
}

function Field<K extends keyof RuleSetForm>(props: {
  field: K;
  form: RuleSetForm;
  set: Setter;
  type?: "number" | "time" | "text";
  helper?: string;
}) {
  const { t } = useTranslation();
  return (
    <Grid size={{ xs: 12, sm: 6, md: 4 }}>
      <TextField
        fullWidth
        type={props.type ?? "number"}
        label={t(`rules.fields.${String(props.field)}`)}
        value={props.form[props.field] as string}
        onChange={(e) => props.set(props.field, e.target.value as RuleSetForm[K])}
        helperText={props.helper}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: { min: 0, step: "any" } }}
      />
    </Grid>
  );
}

function Toggle<K extends keyof RuleSetForm>(props: { field: K; form: RuleSetForm; set: Setter }) {
  const { t } = useTranslation();
  return (
    <Grid size={{ xs: 12, sm: 6, md: 4 }}>
      <FormControlLabel
        label={t(`rules.fields.${String(props.field)}`)}
        control={
          <Switch
            checked={props.form[props.field] as boolean}
            onChange={(e) => props.set(props.field, e.target.checked as RuleSetForm[K])}
          />
        }
      />
    </Grid>
  );
}

/** DE-WEB-05: the company's calculation rules; every save is a new version (FR-CAL-08). */
export function RuleSetPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const versions = useQuery({
    queryKey: keys.ruleSets,
    queryFn: () => listRuleSets({ page: 1, size: 100 }),
  });
  const current = versions.data?.items.find((r) => r.current);
  const [form, setForm] = useState<RuleSetForm | null>(null);
  // FR-CAL-07: a version may apply from a past date; those days are recalculated.
  const [effectiveFrom, setEffectiveFrom] = useState("");
  useEffect(() => setForm(current ? toForm(current) : null), [current]);
  const set: Setter = (key, value) => setForm((f) => (f ? { ...f, [key]: value } : f));

  const onSaved = (r: RuleSet) => {
    notify(t("rules.saved", { version: r.version }));
    void qc.invalidateQueries({ queryKey: keys.ruleSets });
  };
  const save = useMutation({
    mutationFn: () =>
      updateRuleSet((current as RuleSet).id, {
        ...ruleSetBody(form as RuleSetForm),
        effective_from: effectiveFrom || undefined,
      }),
    onSuccess: (r) => {
      setEffectiveFrom("");
      onSaved(r);
    },
  });
  const create = useMutation({
    // Every field has a server default (SRS seed values).
    mutationFn: () => createRuleSet({} as Schemas["RuleSetCreate"]),
    onSuccess: onSaved,
  });

  if (versions.isPending) return <CircularProgress />;
  if (versions.error) return <Alert severity="error">{errorMessage(versions.error, t)}</Alert>;

  if (!current || !form) {
    return (
      <>
        <PageHeader title={t("rules.title")} />
        <Alert
          severity="info"
          action={
            canWrite ? (
              <Button onClick={() => create.mutate()} disabled={create.isPending}>
                {t("rules.createDefault")}
              </Button>
            ) : null
          }
        >
          {t("rules.none")}
        </Alert>
        {create.error ? <Alert severity="error">{errorMessage(create.error, t)}</Alert> : null}
      </>
    );
  }

  const p = { form, set };
  return (
    <>
      <PageHeader
        title={t("rules.title")}
        actions={
          canWrite ? (
            <>
              <Tooltip title={t("rules.appliesFromHelp")}>
                <TextField
                  size="small"
                  type="date"
                  label={t("rules.appliesFrom")}
                  value={effectiveFrom}
                  onChange={(e) => setEffectiveFrom(e.target.value)}
                  slotProps={{ inputLabel: { shrink: true } }}
                />
              </Tooltip>
              <Button variant="contained" onClick={() => save.mutate()} disabled={save.isPending}>
                {t("rules.saveVersion")}
              </Button>
            </>
          ) : null
        }
      />
      <Stack gap={2}>
        <Alert severity="info">
          {t("rules.versionInfo", {
            version: current.version,
            since: new Date(current.effective_from).toLocaleString("fr-FR"),
          })}
        </Alert>
        {save.error ? <Alert severity="error">{errorMessage(save.error, t)}</Alert> : null}
        <fieldset disabled={!canWrite} style={{ border: 0, padding: 0, margin: 0 }}>
          <Stack gap={2}>
            <Section title={t("rules.sections.overtime")}>
              <Choice
                {...p}
                field="overtime_mode"
                options={["NET_SURPLUS", "AFTER_SCHEDULED_END"]}
                prefix="rules.overtimeModes"
              />
              <Choice
                {...p}
                field="ot_validation"
                options={["AUTOMATIC", "REQUIRES_VALIDATION"]}
                prefix="rules.otValidations"
              />
              <Choice
                {...p}
                field="validation_levels"
                options={[1, 2]}
                prefix="rules.validationLevels"
              />
              <Choice
                {...p}
                field="below_threshold_policy"
                options={["DROP", "UNTRACKED"]}
                prefix="rules.belowThreshold"
              />
              <Choice
                {...p}
                field="late_mode"
                options={["FULL", "MINUS_TOLERANCE"]}
                prefix="rules.lateModes"
              />
              <Toggle {...p} field="manager_can_correct" />
            </Section>
            <Section title={t("rules.sections.bases")}>
              <Field {...p} field="weekly_base_h" />
              <Field {...p} field="monthly_base_h" />
              <Field {...p} field="daily_max_normal_h" helper={t("rules.optional")} />
            </Section>
            <Section title={t("rules.sections.calendar")}>
              <Field {...p} field="night_start" type="time" />
              <Field {...p} field="night_end" type="time" />
              <Choice
                {...p}
                field="rest_weekday"
                options={[1, 2, 3, 4, 5, 6, 7]}
                prefix="schedule.weekdays"
              />
              <Choice
                {...p}
                field="holiday_work_mode"
                options={["OVERTIME", "WORKED_HOLIDAY"]}
                prefix="rules.holidayWork"
              />
              <Choice
                {...p}
                field="no_schedule_policy"
                options={["SURPLUS_PENDING", "NORMAL"]}
                prefix="rules.noSchedule"
              />
            </Section>
            <Section title={t("rules.sections.premiums")}>
              <Grid size={12}>
                <Box sx={{ overflowX: "auto" }}>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>{t("rules.category.code")}</TableCell>
                        <TableCell>{t("rules.category.label")}</TableCell>
                        <TableCell>{t("rules.category.dayKind")}</TableCell>
                        <TableCell>{t("rules.category.band")}</TableCell>
                        <TableCell>{t("rules.category.premium")}</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {form.categories.map((c, i) => (
                        <TableRow key={c.code}>
                          <TableCell>{c.code}</TableCell>
                          <TableCell>{c.label}</TableCell>
                          <TableCell>{t(`rules.dayKinds.${c.day_kind}`)}</TableCell>
                          <TableCell>{t(`rules.bands.${c.band}`)}</TableCell>
                          <TableCell>
                            <TextField
                              size="small"
                              type="number"
                              value={c.premium_pct}
                              onChange={(e) =>
                                set(
                                  "categories",
                                  form.categories.map((x, j) =>
                                    j === i ? { ...x, premium_pct: e.target.value } : x,
                                  ),
                                )
                              }
                              slotProps={{
                                htmlInput: { min: 0, "aria-label": `${c.code} %` },
                              }}
                              sx={{ width: 100 }}
                            />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Box>
              </Grid>
            </Section>
            <Section title={t("rules.sections.punching")}>
              <Field {...p} field="duplicate_window_sec" />
              <Field {...p} field="max_shift_minutes" />
              <Field {...p} field="attach_early_min" />
              <Field {...p} field="gps_max_accuracy_m" />
              <Choice
                {...p}
                field="gps_policy"
                options={["ACCEPT_WITH_ANOMALY", "REFUSE"]}
                prefix="rules.gpsPolicies"
              />
              <Choice
                {...p}
                field="out_of_zone_policy"
                options={["ACCEPT_WITH_ANOMALY", "BLOCK"]}
                prefix="rules.outOfZone"
              />
              <Field {...p} field="offline_max_age_h" />
              <Field {...p} field="clock_drift_threshold_sec" />
            </Section>
            <Section title={t("rules.sections.autoExit")}>
              <Toggle {...p} field="auto_exit_enabled" />
              <Field {...p} field="auto_exit_grace_min" />
              <Field {...p} field="auto_exit_confirmations" />
              <Choice
                {...p}
                field="safety_close_policy"
                options={["PLANNED_END", "LAST_KNOWN_INSIDE", "NONE"]}
                prefix="rules.safetyClose"
              />
            </Section>
          </Stack>
        </fieldset>

        <Paper variant="outlined" sx={{ p: 2 }}>
          <Typography variant="subtitle1" component="h2" sx={{ mb: 1, fontWeight: 600 }}>
            {t("rules.history")}
          </Typography>
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>{t("rules.version")}</TableCell>
                  <TableCell>{t("rules.effectiveFrom")}</TableCell>
                  <TableCell>{t("rules.fields.overtime_mode")}</TableCell>
                  <TableCell>{t("rules.fields.ot_validation")}</TableCell>
                  <TableCell />
                </TableRow>
              </TableHead>
              <TableBody>
                {versions.data.items.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell>v{r.version}</TableCell>
                    <TableCell>{new Date(r.effective_from).toLocaleString("fr-FR")}</TableCell>
                    <TableCell>{t(`rules.overtimeModes.${r.overtime_mode}`)}</TableCell>
                    <TableCell>{t(`rules.otValidations.${r.ot_validation}`)}</TableCell>
                    <TableCell>
                      {r.current ? (
                        <Chip size="small" color="primary" label={t("rules.current")} />
                      ) : null}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        </Paper>
      </Stack>
    </>
  );
}
