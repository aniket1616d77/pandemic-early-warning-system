import { describe, expect, it } from "vitest";
import { errorMessage, fmtDate, fmtInt, fmtPct, fmtScore, riskStyle, sourceBadge } from "./format";

describe("formatters", () => {
  it("formats integers and handles empty values", () => {
    expect(fmtInt(1234567)).toBe("12,34,567");
    expect(fmtInt(null)).toBe("-");
    expect(fmtInt(undefined)).toBe("-");
  });

  it("formats scores and percentages", () => {
    expect(fmtScore(0.4567)).toBe("0.46");
    expect(fmtScore(null)).toBe("-");
    expect(fmtPct(0.1234)).toBe("12.3%");
  });

  it("formats ISO dates without timezone drift", () => {
    expect(fmtDate("2024-12-23")).toBe("23 Dec 2024");
    expect(fmtDate("2024-01-01T00:00:00")).toBe("01 Jan 2024");
    expect(fmtDate(null)).toBe("-");
  });
});

describe("risk and provenance styling", () => {
  it("returns a style for each level and falls back to LOW", () => {
    expect(riskStyle("HIGH").hex).toBe("#dc2626");
    expect(riskStyle("MODERATE").text).toContain("amber");
    expect(riskStyle("???")).toEqual(riskStyle("LOW"));
  });

  it("labels simulated data clearly", () => {
    expect(sourceBadge("SYNTHETIC_DEMO").label).toMatch(/simulated/i);
    expect(sourceBadge("SOMETHING").label).toBe("SOMETHING");
  });
});

describe("errorMessage", () => {
  it("reads FastAPI validation errors", () => {
    const err = { response: { data: { errors: [{ field: "name", message: "too short" }] } } };
    expect(errorMessage(err)).toBe("name: too short");
  });

  it("reads string details", () => {
    expect(errorMessage({ response: { data: { detail: "Region not found." } } })).toBe("Region not found.");
  });

  it("explains network failures", () => {
    expect(errorMessage({ code: "ERR_NETWORK", request: {} })).toMatch(/backend/i);
  });
});
