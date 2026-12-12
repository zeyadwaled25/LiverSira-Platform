import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { homeFor } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { WarningIcon } from "./Icons";
import Logo from "./Logo";
import UserMenu from "./UserMenu";

export function Disclaimer() {
  const { t } = useI18n();
  return (
    <div className="disclaimer" role="note">
      <WarningIcon />
      <span>
        <strong>{t("disclaimer.strong")}</strong> {t("disclaimer.rest")}
      </span>
    </div>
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
      <header className="topbar">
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
        <div className="account">
          <UserMenu />
        </div>
      </header>
      {user?.role === "DOCTOR" && user.verification_status && user.verification_status !== "APPROVED" && (
        <VerificationNudge status={user.verification_status} />
      )}
      <Disclaimer />
      <main className="content">
        <Outlet />
      </main>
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
