import { describe, expect, it } from "vitest";
import { compactNaira, formatNaira, formatSigned, parseNaira, ruleValueLabel } from "../src/utils/money";

describe("money", () => {
  it("formats kobo as naira", () => {
    expect(formatNaira(85_000_000)).toBe("₦850,000");
    expect(formatNaira(12_550)).toBe("₦125.50");
    expect(formatSigned(-5_000_000)).toBe("-₦50,000");
  });
  it("parses user input safely", () => {
    expect(parseNaira("₦1,500,000")).toBe(1500000);
    expect(parseNaira("12.50")).toBe(12.5);
    expect(Number.isNaN(parseNaira("1.234"))).toBe(true);
    expect(Number.isNaN(parseNaira("abc"))).toBe(true);
  });
  it("labels rules", () => {
    expect(ruleValueLabel("percent", 1000)).toBe("10%");
    expect(ruleValueLabel("fixed", 5_000_000)).toBe("₦50,000");
    expect(compactNaira(160_000_000)).toBe("₦1.6M");
  });
});
