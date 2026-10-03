import type { Category, RuleSet, RuleSetUpdate } from "./api";

/** Editable copy of a rule set: legal bases in hours, times as "HH:MM". */
export interface RuleSetForm {
  name: string;
  overtime_mode: RuleSet["overtime_mode"];
  late_mode: RuleSet["late_mode"];
  ot_validation: RuleSet["ot_validation"];
  validation_levels: number;
  below_threshold_policy: RuleSet["below_threshold_policy"];
  no_schedule_policy: RuleSet["no_schedule_policy"];
  holiday_work_mode: RuleSet["holiday_work_mode"];
  manager_can_correct: boolean;
  weekly_base_h: string;
  monthly_base_h: string;
  daily_max_normal_h: string;
  night_start: string;
  night_end: string;
  rest_weekday: number;
  gps_policy: RuleSet["gps_policy"];
  gps_max_accuracy_m: string;
  out_of_zone_policy: RuleSet["out_of_zone_policy"];
  auto_exit_enabled: boolean;
  auto_exit_grace_min: string;
  auto_exit_confirmations: string;
  safety_close_policy: RuleSet["safety_close_policy"];
  max_shift_minutes: string;
  attach_early_min: string;
  duplicate_window_sec: string;
  offline_max_age_h: string;
  clock_drift_threshold_sec: string;
  categories: (Omit<Category, "premium_pct"> & { premium_pct: string })[];
}

const hours = (min: number | null | undefined) =>
  min === null || min === undefined ? "" : String(Math.round((min / 60) * 100) / 100);
const minutes = (h: string) => Math.round(Number(h) * 60);
const time = (t: string | undefined) => (t ?? "").slice(0, 5);

export function toForm(r: RuleSet): RuleSetForm {
  return {
    name: r.name,
    overtime_mode: r.overtime_mode,
    late_mode: r.late_mode,
    ot_validation: r.ot_validation,
    validation_levels: r.validation_levels ?? 1,
    below_threshold_policy: r.below_threshold_policy,
    no_schedule_policy: r.no_schedule_policy,
    holiday_work_mode: r.holiday_work_mode,
    manager_can_correct: r.manager_can_correct ?? false,
    weekly_base_h: hours(r.weekly_base_min),
    monthly_base_h: hours(r.monthly_base_min),
    daily_max_normal_h: hours(r.daily_max_normal_min),
    night_start: time(r.night_start),
    night_end: time(r.night_end),
    rest_weekday: r.rest_weekday ?? 7,
    gps_policy: r.gps_policy,
    gps_max_accuracy_m: String(r.gps_max_accuracy_m),
    out_of_zone_policy: r.out_of_zone_policy,
    auto_exit_enabled: r.auto_exit_enabled ?? true,
    auto_exit_grace_min: String(r.auto_exit_grace_min),
    auto_exit_confirmations: String(r.auto_exit_confirmations),
    safety_close_policy: r.safety_close_policy,
    max_shift_minutes: String(r.max_shift_minutes),
    attach_early_min: String(r.attach_early_min),
    duplicate_window_sec: String(r.duplicate_window_sec),
    offline_max_age_h: String(r.offline_max_age_h),
    clock_drift_threshold_sec: String(r.clock_drift_threshold_sec),
    categories: (r.categories ?? []).map((c) => ({
      code: c.code,
      label: c.label,
      day_kind: c.day_kind,
      band: c.band,
      premium_pct: String(Number(c.premium_pct)),
    })),
  };
}

/** PATCH body: every parameter is sent, so the new version is a complete snapshot. */
export function ruleSetBody(f: RuleSetForm): RuleSetUpdate {
  return {
    name: f.name,
    overtime_mode: f.overtime_mode,
    late_mode: f.late_mode,
    ot_validation: f.ot_validation,
    validation_levels: f.validation_levels,
    below_threshold_policy: f.below_threshold_policy,
    no_schedule_policy: f.no_schedule_policy,
    holiday_work_mode: f.holiday_work_mode,
    manager_can_correct: f.manager_can_correct,
    weekly_base_min: minutes(f.weekly_base_h),
    monthly_base_min: minutes(f.monthly_base_h),
    daily_max_normal_min: f.daily_max_normal_h.trim() === "" ? null : minutes(f.daily_max_normal_h),
    night_start: f.night_start,
    night_end: f.night_end,
    rest_weekday: f.rest_weekday,
    gps_policy: f.gps_policy,
    gps_max_accuracy_m: Number(f.gps_max_accuracy_m),
    out_of_zone_policy: f.out_of_zone_policy,
    auto_exit_enabled: f.auto_exit_enabled,
    auto_exit_grace_min: Number(f.auto_exit_grace_min),
    auto_exit_confirmations: Number(f.auto_exit_confirmations),
    safety_close_policy: f.safety_close_policy,
    max_shift_minutes: Number(f.max_shift_minutes),
    attach_early_min: Number(f.attach_early_min),
    duplicate_window_sec: Number(f.duplicate_window_sec),
    offline_max_age_h: Number(f.offline_max_age_h),
    clock_drift_threshold_sec: Number(f.clock_drift_threshold_sec),
    categories: f.categories.map((c) => ({ ...c, premium_pct: c.premium_pct })),
  };
}
