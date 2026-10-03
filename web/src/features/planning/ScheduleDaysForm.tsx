import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import {
  Box,
  Button,
  MenuItem,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
} from "@mui/material";
import { useTranslation } from "react-i18next";

import { hhmm, type Schedule, type ScheduleDayIn, type ScheduleType } from "./api";

type BreakMode = NonNullable<ScheduleDayIn["break_mode"]>;

/** One editable line: an ISO weekday (1 = Monday) or, for SHIFT, a rotation slot. */
export interface DayRow {
  key: number;
  working: boolean;
  start_time: string;
  end_time: string;
  arrival_window_end: string;
  target_minutes: string;
  break_mode: BreakMode;
  break_minutes: string;
  break_min_presence: string;
  tol_late_min: string;
  tol_early_min: string;
  ot_threshold_min: string;
}

const BLANK: Omit<DayRow, "key" | "working"> = {
  start_time: "",
  end_time: "",
  arrival_window_end: "",
  target_minutes: "",
  break_mode: "FIXED",
  break_minutes: "0",
  break_min_presence: "",
  tol_late_min: "0",
  tol_early_min: "0",
  ot_threshold_min: "0",
};

const num = (v: number | null | undefined) => (v === null || v === undefined ? "" : String(v));

/** Editable rows for a schedule: 7 weekdays, or one row per SHIFT rotation slot. */
export function rowsFor(schedule: Pick<Schedule, "schedule_type" | "rotation_slots" | "days">) {
  const shift = schedule.schedule_type === "SHIFT";
  const keys = shift
    ? Array.from({ length: schedule.rotation_slots ?? 1 }, (_, i) => i)
    : [1, 2, 3, 4, 5, 6, 7];
  return keys.map((key): DayRow => {
    const d = schedule.days?.find((x) => (shift ? x.rotation_index : x.weekday) === key);
    if (!d) return { key, working: false, ...BLANK };
    return {
      key,
      working: d.working ?? true,
      start_time: hhmm(d.start_time),
      end_time: hhmm(d.end_time),
      arrival_window_end: hhmm(d.arrival_window_end),
      target_minutes: num(d.target_minutes),
      break_mode: d.break_mode ?? "FIXED",
      break_minutes: num(d.break_minutes),
      break_min_presence: num(d.break_min_presence),
      tol_late_min: num(d.tol_late_min),
      tol_early_min: num(d.tol_early_min),
      ot_threshold_min: num(d.ot_threshold_min),
    };
  });
}

const int = (v: string) => (v.trim() === "" ? 0 : Number(v));
const optInt = (v: string) => (v.trim() === "" ? null : Number(v));
const optTime = (v: string) => (v === "" ? null : v);

/** Row key → i18n key of the problem; empty when the grid can be saved. */
export function validateRows(type: ScheduleType, rows: DayRow[]): Record<number, string> {
  const errors: Record<number, string> = {};
  for (const r of rows) {
    if (!r.working) continue;
    if (!r.start_time || !r.end_time) errors[r.key] = "schedule.errors.times";
    else if (type === "VARIABLE" && (!r.arrival_window_end || !r.target_minutes))
      errors[r.key] = "schedule.errors.variable";
    else if (type === "VARIABLE" && r.arrival_window_end < r.start_time)
      errors[r.key] = "schedule.errors.window";
    else if (r.break_mode === "RULE" && !r.break_min_presence)
      errors[r.key] = "schedule.errors.breakRule";
  }
  return errors;
}

/** API body. Weekdays that are off are simply omitted; every SHIFT slot is sent. */
export function daysBody(type: ScheduleType, rows: DayRow[]): ScheduleDayIn[] {
  const shift = type === "SHIFT";
  return rows
    .filter((r) => shift || r.working)
    .map((r) => ({
      ...(shift ? { rotation_index: r.key } : { weekday: r.key }),
      working: r.working,
      start_time: r.working ? optTime(r.start_time) : null,
      end_time: r.working ? optTime(r.end_time) : null,
      arrival_window_end: type === "VARIABLE" ? optTime(r.arrival_window_end) : null,
      target_minutes: type === "VARIABLE" ? optInt(r.target_minutes) : null,
      break_mode: r.break_mode,
      break_minutes: int(r.break_minutes),
      break_min_presence: r.break_mode === "RULE" ? optInt(r.break_min_presence) : null,
      tol_late_min: int(r.tol_late_min),
      tol_early_min: int(r.tol_early_min),
      ot_threshold_min: int(r.ot_threshold_min),
    }));
}

interface Props {
  type: ScheduleType;
  rows: DayRow[];
  onChange: (rows: DayRow[]) => void;
  errors: Record<number, string>;
  disabled?: boolean;
}

/** Per-weekday (or per-slot) grid of FR-PLN-02 parameters. */
export function ScheduleDaysForm({ type, rows, onChange, errors, disabled }: Props) {
  const { t } = useTranslation();
  const shift = type === "SHIFT";
  const variable = type === "VARIABLE";
  const set = (key: number, patch: Partial<DayRow>) =>
    onChange(rows.map((r) => (r.key === key ? ({ ...r, ...patch } as DayRow) : r)));
  const copyFirst = () => {
    const first = rows[0] as DayRow;
    onChange(rows.map((r, i) => (i === 0 || (!shift && r.key > 5) ? r : { ...first, key: r.key })));
  };

  const small = (key: number, field: keyof DayRow, type_: "time" | "number", width = 96) => {
    const row = rows.find((r) => r.key === key) as DayRow;
    return (
      <TextField
        size="small"
        type={type_}
        value={row[field] as string}
        disabled={disabled || !row.working}
        onChange={(e) => set(key, { [field]: e.target.value })}
        slotProps={{
          htmlInput: {
            "aria-label": `${t(`schedule.fields.${field}`)} ${label(key)}`,
            min: type_ === "number" ? 0 : undefined,
          },
        }}
        sx={{ width }}
      />
    );
  };
  const label = (key: number) =>
    shift ? t("schedule.slot", { n: key + 1 }) : t(`schedule.weekdays.${key}`);

  return (
    <Box sx={{ overflowX: "auto" }}>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>
              {shift ? t("schedule.fields.slot") : t("schedule.fields.weekday")}
            </TableCell>
            <TableCell>{t("schedule.fields.working")}</TableCell>
            <TableCell>{t("schedule.fields.start_time")}</TableCell>
            <TableCell>{t("schedule.fields.end_time")}</TableCell>
            {variable ? (
              <>
                <TableCell>{t("schedule.fields.arrival_window_end")}</TableCell>
                <TableCell>{t("schedule.fields.target_minutes")}</TableCell>
              </>
            ) : null}
            <TableCell>{t("schedule.fields.break_mode")}</TableCell>
            <TableCell>{t("schedule.fields.break_minutes")}</TableCell>
            <TableCell>{t("schedule.fields.tol_late_min")}</TableCell>
            <TableCell>{t("schedule.fields.tol_early_min")}</TableCell>
            <TableCell>{t("schedule.fields.ot_threshold_min")}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.key} selected={!!errors[r.key]}>
              <TableCell sx={{ whiteSpace: "nowrap" }}>
                {label(r.key)}
                {errors[r.key] ? (
                  <Box component="div" sx={{ color: "error.main", fontSize: 12 }}>
                    {t(errors[r.key] ?? "")}
                  </Box>
                ) : null}
              </TableCell>
              <TableCell>
                <Switch
                  checked={r.working}
                  disabled={disabled}
                  onChange={(e) => set(r.key, { working: e.target.checked })}
                  slotProps={{
                    input: { "aria-label": `${t("schedule.fields.working")} ${label(r.key)}` },
                  }}
                />
              </TableCell>
              <TableCell>{small(r.key, "start_time", "time", 120)}</TableCell>
              <TableCell>{small(r.key, "end_time", "time", 120)}</TableCell>
              {variable ? (
                <>
                  <TableCell>{small(r.key, "arrival_window_end", "time", 120)}</TableCell>
                  <TableCell>{small(r.key, "target_minutes", "number")}</TableCell>
                </>
              ) : null}
              <TableCell>
                <TextField
                  select
                  size="small"
                  value={r.break_mode}
                  disabled={disabled || !r.working}
                  onChange={(e) => set(r.key, { break_mode: e.target.value as BreakMode })}
                  sx={{ width: 130 }}
                >
                  {(["NONE", "FIXED", "RULE"] as const).map((m) => (
                    <MenuItem key={m} value={m}>
                      {t(`schedule.breakModes.${m}`)}
                    </MenuItem>
                  ))}
                </TextField>
                {r.break_mode === "RULE" ? (
                  <Box sx={{ mt: 1 }}>{small(r.key, "break_min_presence", "number", 130)}</Box>
                ) : null}
              </TableCell>
              <TableCell>{small(r.key, "break_minutes", "number")}</TableCell>
              <TableCell>{small(r.key, "tol_late_min", "number")}</TableCell>
              <TableCell>{small(r.key, "tol_early_min", "number")}</TableCell>
              <TableCell>{small(r.key, "ot_threshold_min", "number")}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {!disabled && rows.length > 1 ? (
        <Button size="small" startIcon={<ContentCopyIcon />} onClick={copyFirst} sx={{ mt: 1 }}>
          {shift ? t("schedule.copyFirstSlot") : t("schedule.copyMonday")}
        </Button>
      ) : null}
    </Box>
  );
}
