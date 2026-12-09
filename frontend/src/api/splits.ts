import { api } from "./client";
import type { Preview, Run } from "../types";

export const listRuns = () => api.get<Run[]>("/splits").then((r) => r.data);
export const getRun = (id: number) => api.get<Run>(`/splits/${id}`).then((r) => r.data);
export const previewRunNow = () => api.get<Preview[]>("/splits/run-now/preview").then((r) => r.data);
export const runNow = () => api.post<Run[]>("/splits/run-now").then((r) => r.data);
