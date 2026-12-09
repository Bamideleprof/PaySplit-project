export const maskAccount = (n: string) => "*****" + n.slice(-4);
export const copy = async (text: string) => {
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
};
