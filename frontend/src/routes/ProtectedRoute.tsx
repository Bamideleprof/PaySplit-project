import { Navigate, Outlet } from "react-router-dom";
import { TopNav } from "../components/layout/TopNav";
import { useAuth } from "../store/authStore";

export default function ProtectedRoute() {
  const { token, role } = useAuth();
  if (!token) return <Navigate to="/" replace />;
  if (role === "admin") return <Navigate to="/admin" replace />;
  return (<><TopNav /><main id="main" className="mx-auto max-w-6xl px-4"><Outlet /></main></>);
}
