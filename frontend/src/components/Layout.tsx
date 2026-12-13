import { Suspense } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { homeFor } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { ArrowBackIcon, InfoIcon } from "./Icons";
import Institution from "./Institution";
import Logo from "./Logo";
import { SkeletonPage } from "./Skeleton";
import UserMenu from "./UserMenu";

/** What the tool is, said once at the foot of every page instead of a warning bar over each one.
 * The same point is made in full beside the model's output (Case review), where it matters. */
export function Disclaimer() {
  const { t } = useI18n();
  return (
    <footer className="app-foot">
      <InfoIcon size={14} />
      <span>
        <strong>{t("disclaimer.strong")}</strong> {t("disclaimer.rest")}
      </span>
    </footer>
  );
}

export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  const next = lang === "ar" ? "en" : "ar";
  return (
    <button
      type="button"
      className="btn ghost small lang-switch"
      lang={next}
      aria-label={t("lang.switchLabel")}
      onClick={() => setLang(next)}
    >
      {t("lang.switch")}
    </button>
  );
}

export default function Layout() {
  const { user } = useAuth();
  const { t } = useI18n();
  const phase2 = !!user?.features?.phase2_registry;
  return (
    <div className="shell">
      <a href="#main" className="skip-link">
        {t("a11y.skip")}
      </a>
      <header className="topbar">
        <BackButton />
        <NavLink to={homeFor(user?.role)} className="brand">
          <Logo />
          <span dir="ltr">LiverSira AI</span>
        </NavLink>
        <span className="badge hide-sm">{t("app.badge")}</span>
        <nav className="nav" aria-label={t("nav.main")}>
          {/* Links by role are a convenience only; the server checks every request. */}
          {user?.role === "SYSTEM_ADMIN" ? (
            <NavLink to="/admin">{t("nav.admin")}</NavLink>
          ) : user?.role === "PATIENT" ? (
            <NavLink to="/care">{t("nav.care")}</NavLink>
          ) : (
            <>
              <NavLink to="/dashboard">{t("nav.dashboard")}</NavLink>
              <NavLink to="/new">{t("nav.new")}</NavLink>
              <NavLink to="/history">{t("nav.history")}</NavLink>
              {phase2 && <NavLink to="/patients">{t("nav.patients")}</NavLink>}
            </>
          )}
        </nav>
        {/* The institution the app is made for, on the far side from the LiverSira name. */}
        <Institution />
        <div className="account">
          <UserMenu />
        </div>
      </header>
      {user?.role === "DOCTOR" && user.verification_status && user.verification_status !== "APPROVED" && (
        <VerificationNudge status={user.verification_status} />
      )}
      <main className="content" id="main" tabIndex={-1}>
        <Suspense fallback={<SkeletonPage />}>
          <Outlet />
        </Suspense>
      </main>
      <Disclaimer />
    </div>
  );
}

/** Until a doctor is verified, one line says so and links to the request; it goes away once approved. */
function VerificationNudge({ status }: { status: string }) {
  const { t } = useI18n();
  const { pathname } = useLocation();
  if (pathname === "/verification") return null;
  return (
    <div className="nudge" role="note">
      <span>{status === "PENDING" ? t("nudge.pending") : t("nudge.unverified")}</span>
      {status !== "PENDING" && (
        <Link to="/verification" className="btn small">
          {t("nudge.action")}
        </Link>
      )}
    </div>
  );
}

/** Where a page opened inside a section goes back to when there is no earlier page in this tab (a link
 * opened in a new tab, or a reload): a case to History, a patient to Patients, the rest to the home
 * screen. The sections' own pages (Dashboard, New case, History, Patients, …) have no back button. */
function parentOf(pathname: string, home: string): string | null {
  if (/^\/cases\/[^/]+/.test(pathname)) return "/history";
  if (/^\/patients\/[^/]+/.test(pathname)) return "/patients";
  if (["/about", "/account", "/verification"].includes(pathname)) return home;
  return null;
}

/** A back button at the start of the top bar, beside the logo, on the pages opened from another page. */
function BackButton() {
  const { user } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const parent = parentOf(location.pathname, homeFor(user?.role));
  if (!parent) return null;
  // React Router names the first page of a tab "default": nothing of ours to go back to.
  const hasPrevious = location.key !== "default";
  return (
    <button
      type="button"
      className="btn ghost small back-btn"
      aria-label={t("common.backLabel")}
      onClick={() => (hasPrevious ? navigate(-1) : navigate(parent, { replace: true }))}
    >
      <ArrowBackIcon size={18} />
      <span className="hide-sm">{t("common.back")}</span>
    </button>
  );
}
