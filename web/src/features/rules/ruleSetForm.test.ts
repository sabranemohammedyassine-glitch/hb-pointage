import { describe, expect, it } from "vitest";

import type { RuleSet } from "./api";
import { ruleSetBody, toForm } from "./ruleSetForm";

const DEFAULTS = {
  id: 1,
  company_id: 1,
  version: 1,
  name: "Règles par défaut",
  current: true,
  effective_from: "2026-10-19T08:00:00Z",
  created_at: "2026-10-19T08:00:00Z",
  overtime_mode: "NET_SURPLUS",
  late_mode: "FULL",
  ot_validation: "REQUIRES_VALIDATION",
  validation_levels: 1,
  weekly_base_min: 2640,
  monthly_base_min: 11460,
  daily_max_normal_min: null,
  night_start: "21:00:00",
  night_end: "06:00:00",
  rest_weekday: 7,
  below_threshold_policy: "DROP",
  no_schedule_policy: "SURPLUS_PENDING",
  holiday_work_mode: "OVERTIME",
  manager_can_correct: false,
  gps_policy: "ACCEPT_WITH_ANOMALY",
  gps_max_accuracy_m: 100,
  out_of_zone_policy: "ACCEPT_WITH_ANOMALY",
  auto_exit_enabled: true,
  auto_exit_grace_min: 10,
  auto_exit_confirmations: 3,
  safety_close_policy: "PLANNED_END",
  max_shift_minutes: 960,
  attach_early_min: 240,
  duplicate_window_sec: 120,
  offline_max_age_h: 72,
  clock_drift_threshold_sec: 300,
  categories: [
    {
      id: 1,
      code: "WORKDAY_DAY",
      label: "HS",
      day_kind: "WORKDAY",
      band: "DAY",
      premium_pct: "25.00",
    },
  ],
} as unknown as RuleSet;

describe("rule-set form", () => {
  it("shows legal bases in hours and times without seconds", () => {
    const f = toForm(DEFAULTS);
    expect([f.weekly_base_h, f.monthly_base_h, f.daily_max_normal_h]).toEqual(["44", "191", ""]);
    expect([f.night_start, f.night_end]).toEqual(["21:00", "06:00"]);
    expect(f.categories[0]?.premium_pct).toBe("25");
  });

  it("round-trips to a complete PATCH body", () => {
    const f = { ...toForm(DEFAULTS), weekly_base_h: "40", daily_max_normal_h: "9.5" };
    const body = ruleSetBody(f);
    expect(body.weekly_base_min).toBe(2400);
    expect(body.monthly_base_min).toBe(11460);
    expect(body.daily_max_normal_min).toBe(570);
    expect(body.overtime_mode).toBe("NET_SURPLUS");
    expect(body.categories).toEqual([
      { code: "WORKDAY_DAY", label: "HS", day_kind: "WORKDAY", band: "DAY", premium_pct: "25" },
    ]);
  });
});
