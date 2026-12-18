import { describe, expect, it } from "vitest";
import { roleOfToken } from "../src/utils/jwt";

function makeToken(payload: object): string {
  const encoded = btoa(JSON.stringify(payload))
    .replace(/=/g, "");

  return `header.${encoded}.signature`;
}

describe("JWT role decoder", () => {
  it("recognises an admin token", () => {
    expect(roleOfToken(makeToken({ role: "admin" }))).toBe("admin");
  });

  it("recognises a customer token", () => {
    expect(roleOfToken(makeToken({ role: "user" }))).toBe("user");
  });

  it("rejects an unsupported or missing role", () => {
    expect(roleOfToken(makeToken({ role: "superadmin" }))).toBeNull();
    expect(roleOfToken(makeToken({ sub: "123" }))).toBeNull();
  });

  it("handles missing or malformed tokens safely", () => {
    expect(roleOfToken(null)).toBeNull();
    expect(roleOfToken("invalid-token")).toBeNull();
    expect(roleOfToken("header.not-valid-json.signature")).toBeNull();
  });
});
