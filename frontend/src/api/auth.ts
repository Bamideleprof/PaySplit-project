import { api } from "./client";
import type { Me } from "../types";

export const register = (b: { first_name: string; last_name: string; email: string; password: string; confirm_password: string }) => api.post("/auth/register", b);
export const verifyEmail = (email: string, code: string) => api.post<{ access_token: string }>("/auth/verify-email", { email, code }).then((r) => r.data);
export const resendCode = (email: string) => api.post("/auth/resend-code", { email });
export const login = (email: string, password: string) => api.post<{ access_token: string }>("/auth/login", { email, password }).then((r) => r.data);
export const adminLogin = (email: string, password: string) => api.post<{ access_token: string }>("/auth/admin/login", { email, password }).then((r) => r.data);
export const forgotPassword = (email: string) => api.post("/auth/forgot-password", { email });
export const resetPassword = (email: string, code: string, new_password: string) => api.post("/auth/reset-password", { email, code, new_password });
export const getMe = () => api.get<Me>("/me").then((r) => r.data);
export const updateMe = (b: Partial<{ first_name: string; last_name: string; phone: string; notification_prefs: Record<string, boolean> }>) => api.patch<Me>("/me", b).then((r) => r.data);
export const changePassword = (current_password: string, new_password: string) => api.post("/me/change-password", { current_password, new_password });
