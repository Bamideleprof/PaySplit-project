import axios, { AxiosError } from "axios";
import { useAuth } from "../store/authStore";

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? "http://localhost:8000/v1" });

api.interceptors.request.use((cfg) => {
  const t = useAuth.getState().token;
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});
api.interceptors.response.use((r) => r, (e: AxiosError) => {
  if (e.response?.status === 401 && useAuth.getState().token) useAuth.getState().logout();
  return Promise.reject(e);
});

type Detail = { code?: string; message?: string } | string | { msg: string }[];
export function errMsg(e: unknown): string {
  const ax = e as AxiosError<{ detail?: Detail }>;
  const d = ax.response?.data?.detail;
  if (!ax.response) return "Can't reach the server. Check your connection and try again.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x.msg.replace(/^Value error, /, "")).join(" ");
  return d?.message ?? "Something went wrong. Please try again.";
}
export function errCode(e: unknown): string | undefined {
  const d = (e as AxiosError<{ detail?: { code?: string } }>).response?.data?.detail;
  return typeof d === "object" && d && !Array.isArray(d) ? d.code : undefined;
}
export async function download(path: string, filename: string, params?: Record<string, string>) {
  const r = await api.get(path, { params, responseType: "blob" });
  const url = URL.createObjectURL(r.data);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
