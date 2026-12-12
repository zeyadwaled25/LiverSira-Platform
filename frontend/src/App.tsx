import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { homeFor } from "./api";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import AuthPage from "./pages/AuthPage";
import NewCasePage from "./pages/NewCasePage";
import CaseReviewPage from "./pages/CaseReviewPage";
import HistoryPage from "./pages/HistoryPage";
import AboutPage from "./pages/AboutPage";
import AccountPage from "./pages/AccountPage";
import AdminPage from "./pages/AdminPage";
import VerificationPage from "./pages/VerificationPage";
import PatientsPage from "./pages/PatientsPage";
import CarePage from "./pages/CarePage";
import InvitePage from "./pages/InvitePage";
import DashboardPage from "./pages/DashboardPage";
import PatientPage from "./pages/PatientPage";

/** UX only: the server checks the role on every request. Each account type starts on its own screen. */
function Home() {
  const { user } = useAuth();
  return <Navigate to={homeFor(user?.role)} replace />;
}

function RequireRole({ role, children }: { role: string; children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === role ? <>{children}</> : <Navigate to="/" replace />;
}

/** Once a doctor is verified the request screen is not needed: their details live under Account. */
function UntilVerified({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.verification_status === "APPROVED" ? <Navigate to="/account" replace /> : <>{children}</>;
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="center muted">Loading…</div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/signup" element={<AuthPage mode="signup" />} />
      <Route path="/invite" element={<InvitePage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<Home />} />
        <Route
          path="/dashboard"
          element={
            <RequireRole role="DOCTOR">
              <DashboardPage />
            </RequireRole>
          }
        />
        <Route
          path="/new"
          element={
            <RequireRole role="DOCTOR">
              <NewCasePage />
            </RequireRole>
          }
        />
        <Route
          path="/cases/:id"
          element={
            <RequireRole role="DOCTOR">
              <CaseReviewPage />
            </RequireRole>
          }
        />
        <Route
          path="/history"
          element={
            <RequireRole role="DOCTOR">
              <HistoryPage />
            </RequireRole>
          }
        />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/account" element={<AccountPage />} />
        <Route
          path="/verification"
          element={
            <RequireRole role="DOCTOR">
              <UntilVerified>
                <VerificationPage />
              </UntilVerified>
            </RequireRole>
          }
        />
        <Route
          path="/patients"
          element={
            <RequireRole role="DOCTOR">
              <PatientsPage />
            </RequireRole>
          }
        />
        <Route
          path="/patients/:id"
          element={
            <RequireRole role="DOCTOR">
              <PatientPage />
            </RequireRole>
          }
        />
        <Route
          path="/care"
          element={
            <RequireRole role="PATIENT">
              <CarePage />
            </RequireRole>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireRole role="SYSTEM_ADMIN">
              <AdminPage />
            </RequireRole>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
