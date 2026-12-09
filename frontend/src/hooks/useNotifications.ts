import { useQuery } from "@tanstack/react-query";
import { listNotifications } from "../api/notifications";

export const useNotifications = () => useQuery({ queryKey: ["notifications"], queryFn: listNotifications, refetchInterval: 20000 });
