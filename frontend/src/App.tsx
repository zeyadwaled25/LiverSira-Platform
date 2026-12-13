import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { lazy, Suspense, type ReactNode } from "react";
import { homeFor } from "./api";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import AuthPage from "./pages/AuthPage";
import NewCasePage from "./pages/NewCasePage";
import CaseReviewPage from "./pages/CaseReviewPage";
import HistoryPage from "./pages/HistoryPage";
import DashboardPage from "./pages/DashboardPage";
import { SkeletonPage } from "./components/Skeleton";

// The doctor's everyday screens (dashboard, new case, case review, history) are in the main bundle;
// the rest load when first opened, behind a skeleton (Layout's Suspense).
const AboutPage = lazy(() => import("./pages/AboutPage"));
const AccountPage = lazy(() => import("./pages/AccountPage"));
const AdminPage = lazy(() => import("./pages/AdminPage"));
const VerificationPage = lazy(() => import("./pages/VerificationPage"));
const PatientsPage = lazy(() => import("./pages/PatientsPage"));
const PatientPage = lazy(() => import("./pages/PatientPage"));
const CarePage = lazy(() => import("./pages/CarePage"));
const InvitePage = lazy(() => import("./pages/InvitePage"));
const GoogleCallbackPage = lazy(() => import("./pages/GoogleCallbackPage"));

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
  if (loading) return <SkeletonPage />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/signup" element={<AuthPage mode="signup" />} />
      <Route
        path="/auth/google"
        element={
          <Suspense fallback={<SkeletonPage />}>
            <GoogleCallbackPage />
          </Suspense>
        }
      />
      <Route
        path="/invite"
        element={
          <Suspense fallback={<SkeletonPage />}>
            <InvitePage />
          </Suspense>
        }
      />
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
