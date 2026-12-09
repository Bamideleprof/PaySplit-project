import { api } from "./client";
import type { KycStatus } from "../types";

export const getKyc = () => api.get<KycStatus>("/kyc").then((r) => r.data);
export const saveProfile = (country: string, phone: string) => api.post<KycStatus>("/kyc/profile", { country, phone }).then((r) => r.data);
export const submitIdentity = (id_type: "bvn" | "nin", id_number: string) => api.post<KycStatus>("/kyc/identity", { id_type, id_number }).then((r) => r.data);
export const submitLiveness = (id_number: string, selfie_image: string) => api.post<KycStatus>("/kyc/liveness", { id_number, selfie_image }).then((r) => r.data);
export const startHostedSession = () => api.post<{ url: string }>("/kyc/session").then((r) => r.data);
