import { useQuery } from "@tanstack/react-query";
import { getMe } from "../api/auth";
import { useAuth } from "../store/authStore";

/** The signed-in customer's profile (null while loading or signed out). */
export function useMe() {
  const token = useAuth((s) => s.token);
  return useQuery({ queryKey: ["me"], queryFn: getMe, enabled: !!token });
}
