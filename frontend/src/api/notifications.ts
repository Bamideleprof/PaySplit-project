import { api } from "./client";
import type { Notification } from "../types";

export const listNotifications = () =>
  api.get<{ items: Notification[]; unread: number }>("/notifications").then((r) => r.data);

export const markRead = (id: number) =>
  api.post(`/notifications/${id}/read`);

export const readAll = () =>
  api.post("/notifications/read-all");
