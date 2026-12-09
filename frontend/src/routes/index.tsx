import { Route, Routes, Navigate } from "react-router-dom";
import AdminLoginPage from "../features/admin/AdminLoginPage";
import AdminOverviewPage from "../features/admin/AdminOverviewPage";
import AdminSettingsPage from "../features/admin/AdminSettingsPage";
import ManageUsersPage from "../features/admin/ManageUsersPage";
import UserDetailPage from "../features/admin/UserDetailPage";
import BeneficiaryDetailPage from "../features/beneficiaries/BeneficiaryDetailPage";
import DashboardPage from "../features/dashboard/DashboardPage";
import KycPage from "../features/kyc/KycPage";
import LandingPage from "../features/landing/LandingPage";
import RulesPage from "../features/rules/RulesPage";
import SettingsPage from "../features/settings/SettingsPage";
import SplitHistoryPage from "../features/splits/SplitHistoryPage";
import TransactionsPage from "../features/transactions/TransactionsPage";
import DestinationsPage from "../features/wallets/DestinationsPage";
import WalletDetailPage from "../features/wallets/WalletDetailPage";
import AdminRoute from "./AdminRoute";
import ProtectedRoute from "./ProtectedRoute";

export default function AppRoutes() {
  return (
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
  );
}
