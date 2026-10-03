import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { json, mockFetch, renderWithProviders } from "../../test/utils";
import { decisionErrors, type ValidationRow } from "./api";
import { DecisionDialog } from "./DecisionDialog";

const ROW = {
  day: {
    id: 42,
    employee_name: "Idrissi Youssef",
    matricule: "EMP-009",
    work_date: "2026-05-12",
    ot_candidate_min: 66,
    ot_by_category: { WORKDAY_DAY: 66 },
  },
  validation_levels: 2,
  manager_decision: null,
} as unknown as ValidationRow;

describe("decision rules (FR-VAL-02/03)", () => {
  const form = { decision: "ADJUST" as const, minutes: "45", comment: "" };
  it("bounds the adjusted minutes by the candidate", () => {
    expect(decisionErrors({ ...form, comment: "ok" }, 66)).toEqual({});
    expect(decisionErrors({ ...form, minutes: "67", comment: "ok" }, 66).minutes).toBe(
      "validation.errors.aboveCandidate",
    );
    expect(decisionErrors({ ...form, minutes: "-1", comment: "ok" }, 66).minutes).toBeDefined();
    expect(decisionErrors({ ...form, minutes: "", comment: "ok" }, 66).minutes).toBeDefined();
  });

  it("requires a comment to adjust, reject or override", () => {
    expect(decisionErrors(form, 66).comment).toBe("validation.errors.comment");
    expect(
      decisionErrors({ decision: "REJECT", minutes: "", comment: "" }, 66).comment,
    ).toBeDefined();
    expect(decisionErrors({ decision: "APPROVE", minutes: "", comment: "" }, 66)).toEqual({});
    expect(
      decisionErrors({ decision: "APPROVE", minutes: "", comment: "" }, 66, true).comment,
    ).toBeDefined();
  });
});

describe("DecisionDialog", () => {
  it("adjusts to 45 of 66 minutes with a comment", async () => {
    const { calls } = mockFetch({
      "POST /api/v1/attendance-days/42/ot-validations": () => json({}, 201),
    });
    const onDone = vi.fn();
    renderWithProviders(
      <DecisionDialog row={ROW} decision="ADJUST" level={1} onClose={vi.fn()} onDone={onDone} />,
    );
    const dialog = await screen.findByRole("dialog");
    const minutes = within(dialog).getByLabelText(/Minutes/);
    fireEvent.change(minutes, { target: { value: "70" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Ajuster" }));
    expect(await within(dialog).findByText(/plus que les HS candidates/)).toBeInTheDocument();
    fireEvent.change(minutes, { target: { value: "45" } });
    fireEvent.change(within(dialog).getByLabelText(/Commentaire/), {
      target: { value: "45 min justifiées" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Ajuster" }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(await calls[0]?.json()).toEqual({
      decision: "ADJUST",
      minutes: 45,
      comment: "45 min justifiées",
    });
  });
});
