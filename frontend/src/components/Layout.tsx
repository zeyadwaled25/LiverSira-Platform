import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { WarningIcon } from "./Icons";
import Logo from "./Logo";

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
  const { user, signOut } = useAuth();
  const { t } = useI18n();
  const phase2 = !!user?.features?.phase2_registry;
  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <Logo />
          <span dir="ltr">LiverSira AI</span>
        </NavLink>
        <span className="badge">{t("app.badge")}</span>
        <nav className="nav" aria-label={t("nav.main")}>
          {/* Links by role are a convenience only; the server checks every request. */}
          {user?.role === "SYSTEM_ADMIN" ? (
            <NavLink to="/admin">{t("nav.admin")}</NavLink>
          ) : user?.role === "PATIENT" ? (
            <NavLink to="/care">{t("nav.care")}</NavLink>
          ) : (
            <>
              <NavLink to="/" end>
                {t("nav.new")}
              </NavLink>
              <NavLink to="/history">{t("nav.history")}</NavLink>
            </>
          )}
          {user?.role === "DOCTOR" && phase2 && <NavLink to="/patients">{t("nav.patients")}</NavLink>}
          {user?.role === "DOCTOR" && <NavLink to="/verification">{t("nav.verification")}</NavLink>}
          <NavLink to="/about">{t("nav.about")}</NavLink>
          <NavLink to="/account">{t("nav.account")}</NavLink>
        </nav>
        <div className="account">
          <LanguageSwitch />
          <span className="muted small hide-sm">{user?.full_name}</span>
          <button type="button" className="btn ghost small" onClick={signOut}>
            {t("auth.signOut")}
          </button>
        </div>
      </header>
      <Disclaimer />
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
