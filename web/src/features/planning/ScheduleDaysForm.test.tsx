import { fireEvent, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { renderWithProviders } from "../../test/utils";
import type { Schedule } from "./api";
import { daysBody, rowsFor, ScheduleDaysForm, validateRows, type DayRow } from "./ScheduleDaysForm";

const SIEGE = {
  schedule_type: "FIXED",
  rotation_slots: null,
  days: [1, 2, 3, 4, 5].map((weekday) => ({
    id: weekday,
    weekday,
    rotation_index: null,
    working: true,
    start_time: "08:30:00",
    end_time: "16:30:00",
    break_mode: "FIXED",
    break_minutes: 30,
    tol_late_min: 10,
    tol_early_min: 0,
    ot_threshold_min: 0,
  })),
} as unknown as Schedule;

describe("schedule day grid helpers", () => {
  it("expands a FIXED schedule to seven weekdays, weekend off", () => {
    const rows = rowsFor(SIEGE);
    expect(rows.map((r) => r.key)).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(rows[0]).toMatchObject({ working: true, start_time: "08:30", break_minutes: "30" });
    expect(rows[6]?.working).toBe(false);
  });

  it("omits days off from the body and converts numbers", () => {
    const body = daysBody("FIXED", rowsFor(SIEGE));
    expect(body).toHaveLength(5);
    expect(body[0]).toMatchObject({
      weekday: 1,
      working: true,
      start_time: "08:30",
      end_time: "16:30",
      break_minutes: 30,
      tol_late_min: 10,
      arrival_window_end: null,
      target_minutes: null,
    });
  });

  it("sends every SHIFT slot, including the ones off", () => {
    const shift = {
      schedule_type: "SHIFT",
      rotation_slots: 2,
      days: [{ rotation_index: 0, working: true, start_time: "22:00:00", end_time: "06:00:00" }],
    } as unknown as Schedule;
    const body = daysBody("SHIFT", rowsFor(shift));
    expect(body.map((d) => [d.rotation_index, d.working])).toEqual([
      [0, true],
      [1, false],
    ]);
    expect(body[1]?.start_time).toBeNull();
  });

  it("flags incomplete working days per type", () => {
    const rows: DayRow[] = rowsFor(SIEGE).map((r) => (r.key === 2 ? { ...r, end_time: "" } : r));
    expect(validateRows("FIXED", rows)).toEqual({ 2: "schedule.errors.times" });
    expect(validateRows("VARIABLE", rowsFor(SIEGE))[1]).toBe("schedule.errors.variable");
    const rule = rowsFor(SIEGE).map((r) => ({ ...r, break_mode: "RULE" as const }));
    expect(validateRows("FIXED", rule)[1]).toBe("schedule.errors.breakRule");
  });
});

function Harness() {
  const [rows, setRows] = useState(rowsFor(SIEGE));
  return (
    <>
      <ScheduleDaysForm type="FIXED" rows={rows} onChange={setRows} errors={{}} />
      <output data-testid="saturday">{String(rows[5]?.working)}</output>
      <output data-testid="tuesday-start">{rows[1]?.start_time}</output>
    </>
  );
}

describe("ScheduleDaysForm", () => {
  it("toggles a day and copies Monday to the other weekdays", () => {
    renderWithProviders(<Harness />);
    fireEvent.click(screen.getByLabelText("Travaillé Samedi"));
    expect(screen.getByTestId("saturday")).toHaveTextContent("true");

    fireEvent.change(screen.getByLabelText("Début Lundi"), { target: { value: "07:30" } });
    fireEvent.click(screen.getByRole("button", { name: /Appliquer le lundi/ }));
    expect(screen.getByTestId("tuesday-start")).toHaveTextContent("07:30");
  });
});
