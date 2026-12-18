import { Navigate, Outlet } from "react-router-dom";
import { TopNav } from "../components/layout/TopNav";
import { useAuth } from "../store/authStore";

export default function AdminRoute() {
  const { token, role } = useAuth();
  if (!token || role !== "admin") return <Navigate to="/admin/login" replace />;
  return (<><TopNav admin /><main id="main" className="mx-auto max-w-6xl px-4"><Outlet /></main></>);
}
