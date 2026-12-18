import { lazy, Suspense } from "react";
import { Route, Routes, Navigate } from "react-router-dom";
import AdminLoginPage from "../features/admin/AdminLoginPage";
import LandingPage from "../features/landing/LandingPage";
import AdminRoute from "./AdminRoute";
import ProtectedRoute from "./ProtectedRoute";

const AdminOverviewPage = lazy(() => import("../features/admin/AdminOverviewPage"));
const AdminSettingsPage = lazy(() => import("../features/admin/AdminSettingsPage"));
const ManageUsersPage = lazy(() => import("../features/admin/ManageUsersPage"));
const UserDetailPage = lazy(() => import("../features/admin/UserDetailPage"));

const BeneficiaryDetailPage = lazy(() => import("../features/beneficiaries/BeneficiaryDetailPage"));
const DashboardPage = lazy(() => import("../features/dashboard/DashboardPage"));
const KycPage = lazy(() => import("../features/kyc/KycPage"));
const RulesPage = lazy(() => import("../features/rules/RulesPage"));
const SettingsPage = lazy(() => import("../features/settings/SettingsPage"));
const SplitHistoryPage = lazy(() => import("../features/splits/SplitHistoryPage"));
const TransactionsPage = lazy(() => import("../features/transactions/TransactionsPage"));
const DestinationsPage = lazy(() => import("../features/wallets/DestinationsPage"));
const WalletDetailPage = lazy(() => import("../features/wallets/WalletDetailPage"));

function RouteLoading() {
  return (
    <div
      className="flex min-h-[40vh] items-center justify-center"
      role="status"
      aria-live="polite"
    >
      <span className="h-8 w-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      <span className="sr-only">Loading page...</span>
    </div>
  );
}

export default function AppRoutes() {
  return (
    <Suspense fallback={<RouteLoading />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/admin/login" element={<AdminLoginPage />} />

        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/kyc" element={<KycPage />} />
          <Route path="/transactions" element={<TransactionsPage />} />
          <Route path="/destinations" element={<DestinationsPage />} />
          <Route path="/destinations/wallets/:id" element={<WalletDetailPage />} />
          <Route path="/destinations/beneficiaries/:id" element={<BeneficiaryDetailPage />} />
          <Route path="/rules" element={<RulesPage />} />
          <Route path="/splits" element={<SplitHistoryPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>

        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<AdminOverviewPage />} />
          <Route path="/admin/users" element={<ManageUsersPage />} />
          <Route path="/admin/users/:id" element={<UserDetailPage />} />
          <Route path="/admin/settings" element={<AdminSettingsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
