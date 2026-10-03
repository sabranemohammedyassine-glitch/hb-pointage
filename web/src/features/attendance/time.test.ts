import { describe, expect, it } from "vitest";

import { frDate, localInput, zonedIso } from "./time";

describe("site time helpers", () => {
  it("adds the Casablanca offset, including the Ramadan change", () => {
    expect(zonedIso("2026-05-12T16:30")).toBe("2026-05-12T16:30:00+01:00");
    // During Ramadan 2026 Morocco is back on UTC+0.
    expect(zonedIso("2026-03-01T08:00")).toBe("2026-03-01T08:00:00+00:00");
    expect(zonedIso("2026-05-12T16:30", "UTC")).toBe("2026-05-12T16:30:00+00:00");
  });

  it("round-trips an instant through a datetime-local value", () => {
    expect(localInput("2026-05-12T15:30:00Z")).toBe("2026-05-12T16:30");
    expect(zonedIso(localInput("2026-05-12T15:30:00Z"))).toBe("2026-05-12T16:30:00+01:00");
  });

  it("formats dates the French way", () => {
    expect(frDate("2026-05-12")).toBe("12/05/2026");
    expect(frDate(null)).toBe("");
  });
});
