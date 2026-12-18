export type UserRole = "user" | "admin";

export function roleOfToken(token: string | null): UserRole | null {
  if (!token) return null;

  try {
    const payload = token.split(".")[1];
    if (!payload) return null;

    const base64 = payload
      .replace(/-/g, "+")
      .replace(/_/g, "/")
      .padEnd(Math.ceil(payload.length / 4) * 4, "=");

    const decoded = JSON.parse(atob(base64)) as { role?: unknown };

    if (decoded.role === "admin") return "admin";
    if (decoded.role === "user") return "user";

    return null;
  } catch {
    return null;
  }
}
