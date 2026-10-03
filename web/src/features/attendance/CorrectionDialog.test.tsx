import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { json, mockFetch, renderWithProviders } from "../../test/utils";
import type { DayDetail } from "./api";
import {
  CorrectionDialog,
  correctionBody,
  correctionErrors,
  type CorrectionForm,
} from "./CorrectionDialog";

const DAY = {
  id: 42,
  employee_id: 7,
  employee_name: "Idrissi Youssef",
  matricule: "EMP-009",
  work_date: "2026-05-12",
  status: "TO_REVIEW",
  expected_in: "2026-05-12T07:30:00Z",
  expected_out: "2026-05-12T15:30:00Z",
  site_id: 1,
  anomalies: [{ id: 5, code: "MISSING_OUT", severity: "BLOCKING", status: "OPEN", punch_id: 9 }],
  all_anomalies: [
    { id: 5, code: "MISSING_OUT", severity: "BLOCKING", status: "OPEN", punch_id: 9 },
  ],
  punches: [
    {
      id: 9,
      punch_type: "IN",
      source: "MANUAL",
      status: "ACCEPTED",
      event_time: "2026-05-12T07:42:00Z",
      effective_time: "2026-05-12T07:42:00Z",
      effective_type: "IN",
      removed: false,
      adjusted: false,
    },
  ],
  corrections: [],
  validations: [],
  audit: [],
} as unknown as DayDetail;

const FORM: CorrectionForm = {
  action: "ADD_PUNCH",
  punch_id: "",
  anomaly_id: "",
  time: "2026-05-12T16:30",
  punch_type: "OUT",
  site_id: "",
  absence_type: "OTHER",
  reason: "",
};

describe("correction rules (FR-ANO-03)", () => {
  it("requires a reason and the fields of each action", () => {
    expect(correctionErrors(FORM)).toEqual({ reason: "correction.errors.reason" });
    expect(correctionErrors({ ...FORM, reason: "  ab " }).reason).toBeDefined();
    expect(correctionErrors({ ...FORM, action: "ADJUST_TIME", reason: "Oubli" })).toEqual({
      punch_id: "correction.errors.punch",
    });
    expect(correctionErrors({ ...FORM, action: "DISMISS_ANOMALY", reason: "Revu" })).toEqual({
      anomaly_id: "correction.errors.anomaly",
    });
    expect(correctionErrors({ ...FORM, action: "MARK_ABSENCE", reason: "Malade" })).toEqual({});
  });

  it("sends the site time with its offset and only the action's fields", () => {
    expect(correctionBody({ ...FORM, reason: " Oubli de badge " })).toEqual({
      action: "ADD_PUNCH",
      reason: "Oubli de badge",
      event_time: "2026-05-12T16:30:00+01:00",
      punch_type: "OUT",
    });
    expect(
      correctionBody({ ...FORM, action: "NEUTRALIZE", punch_id: "9", reason: "Doublon" }),
    ).toEqual({
      action: "NEUTRALIZE",
      reason: "Doublon",
      punch_id: 9,
    });
  });
});

describe("CorrectionDialog", () => {
  it("blocks the submission without a reason, then posts the correction", async () => {
    const { calls } = mockFetch({
      "POST /api/v1/attendance-days/42/corrections": () => json(DAY, 201),
    });
    const onDone = vi.fn();
    renderWithProviders(
      <CorrectionDialog
        open
        day={DAY}
        sites={[]}
        managerMode={false}
        onClose={vi.fn()}
        onDone={onDone}
      />,
    );
    const dialog = await screen.findByRole("dialog");
    // Prefilled from the day: a missing OUT at the planned end (16:30 site time).
    expect(within(dialog).getByLabelText(/Nouvelle heure/)).toHaveValue("2026-05-12T16:30");
    fireEvent.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    expect(await within(dialog).findByText(/Indiquez un motif/)).toBeInTheDocument();
    expect(calls).toHaveLength(0);

    fireEvent.change(within(dialog).getByLabelText(/Motif/), {
      target: { value: "Oubli de pointage confirmé" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(await calls[0]?.json()).toEqual({
      action: "ADD_PUNCH",
      reason: "Oubli de pointage confirmé",
      event_time: "2026-05-12T16:30:00+01:00",
      punch_type: "OUT",
    });
  });

  it("tells a manager that HR confirms the correction", async () => {
    renderWithProviders(
      <CorrectionDialog open day={DAY} sites={[]} managerMode onClose={vi.fn()} onDone={vi.fn()} />,
    );
    expect(await screen.findByText(/après confirmation par les RH/)).toBeInTheDocument();
  });
});
