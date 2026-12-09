/** All amounts from the API are integer kobo. Convert only at the edge. */
export function formatNaira(kobo: number | null | undefined): string {
  const k = kobo ?? 0;
  const naira = k / 100;
  return "₦" + naira.toLocaleString("en-NG", { minimumFractionDigits: k % 100 ? 2 : 0, maximumFractionDigits: 2 });
}

export function formatSigned(kobo: number): string {
  return (kobo < 0 ? "-" : "+") + formatNaira(Math.abs(kobo));
}

export function compactNaira(kobo: number): string {
  const n = kobo / 100;
  if (Math.abs(n) >= 1_000_000) return "₦" + (n / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (Math.abs(n) >= 1_000) return "₦" + Math.round(n / 1_000) + "K";
  return "₦" + n;
}

/** "1,500,000" or "1500000.50" -> number of naira (for sending to the API). NaN if invalid. */
export function parseNaira(input: string): number {
  const cleaned = input.replace(/[₦,\s]/g, "");
  return /^\d+(\.\d{1,2})?$/.test(cleaned) ? Number(cleaned) : NaN;
}

export function ruleValueLabel(method: string, value: number): string {
  return method === "percent" ? `${value / 100}%` : formatNaira(value);
}
