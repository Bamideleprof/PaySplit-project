import { Navigate } from "react-router-dom";
import { adminLogin } from "../../api/auth";
import { Logo } from "../../components/layout/TopNav";
import { useAuth } from "../../store/authStore";
import { LoginForm } from "../auth/LoginForm";

export default function AdminLoginPage() {
  const role = useAuth((s) => s.role);
  if (role === "admin") return <Navigate to="/admin" replace />;
  return (
    <div className="min-h-screen bg-white">
      <header className="border-b border-slate-100 px-6 py-4"><Logo /></header>
      <main id="main" className="mx-auto mt-20 max-w-sm px-4"><h1 className="text-center text-xl font-semibold">Welcome back!</h1><p className="mb-6 text-center text-xs text-ink-soft">Admin sign in</p><LoginForm admin doLogin={adminLogin} /></main>
    </div>
  );
}
