import { useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";
import { BookIcon, ChevronDownIcon, GlobeIcon, LogoutIcon, ShieldIcon, UserIcon, VerifiedIcon } from "./Icons";

export function initials(name: string | undefined): string {
  const parts = (name ?? "").trim().split(/\s+/).filter(Boolean);
  const letters = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}

/** The signed-in user's name and avatar; a click opens the account menu (account details, sign out...). */
export default function UserMenu() {
  const { user, signOut } = useAuth();
  const { t, lang, setLang } = useI18n();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const location = useLocation();
  const menuId = useId();

  useEffect(() => setOpen(false), [location.pathname]);
  // On open, focus goes to the first item, as in any menu.
  useEffect(() => {
    if (open) box.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        button.current?.focus();
      }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // Arrow keys, Home and End move between the items (WAI-ARIA menu pattern).
  function moveFocus(e: ReactKeyboardEvent<HTMLDivElement>) {
    const items = Array.from(e.currentTarget.querySelectorAll<HTMLElement>('[role="menuitem"]'));
    const at = items.indexOf(document.activeElement as HTMLElement);
    const next =
      e.key === "ArrowDown"
        ? (at + 1) % items.length
        : e.key === "ArrowUp"
          ? (at - 1 + items.length) % items.length
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? items.length - 1
              : -1;
    if (next < 0) return;
    e.preventDefault();
    items[next]?.focus();
  }

  if (!user) return null;
  const doctor = user.role === "DOCTOR";
  const verified = doctor && user.verification_status === "APPROVED";
  const roleKey = `role.${user.role}`;
  const statusKey = `verify.${user.verification_status}`;
  const roleText = user.role && hasKey(roleKey) ? t(roleKey) : user.role;
  return (
    <div className="user-menu" ref={box}>
      <button
        ref={button}
        type="button"
        className="user-trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={t("menu.open", { name: user.full_name })}
        onClick={() => setOpen((v) => !v)}
      >
        <span className={`avatar${verified ? " verified" : ""}`} aria-hidden="true">
          {initials(user.full_name)}
        </span>
        <span className="user-name hide-sm">
          <bdi>{user.full_name}</bdi>
          {verified && (
            <span className="verified-mark" title={t("verify.APPROVED")}>
              <VerifiedIcon size={14} />
            </span>
          )}
        </span>
        <ChevronDownIcon size={14} />
      </button>
      {open && (
        <div
          className="menu"
          role="menu"
          id={menuId}
          aria-label={t("menu.label")}
          onKeyDown={moveFocus}
          onClick={(e) => {
            // Any choice closes the menu, even one that stays on this page (language, account details).
            if ((e.target as HTMLElement).closest('[role="menuitem"]')) {
              setOpen(false);
              button.current?.focus();
            }
          }}
        >
          <div className="menu-head">
            <span className="avatar large" aria-hidden="true">
              {initials(user.full_name)}
            </span>
            <span>
              <strong>
                <bdi>{user.full_name}</bdi>
              </strong>
              <span className="muted small block" dir="ltr">
                {user.email}
              </span>
              <span className="menu-role">
                {roleText}
                {doctor && (
                  <span
                    className={`status-pill${verified ? " ok" : user.verification_status === "PENDING" ? " warn" : ""}`}
                  >
                    {verified && <VerifiedIcon size={12} />}{" "}
                    {hasKey(statusKey) ? t(statusKey) : t("verify.NOT_SUBMITTED")}
                  </span>
                )}
              </span>
            </span>
          </div>
          <Link to="/account" role="menuitem" className="menu-item">
            <UserIcon /> {t("menu.account")}
          </Link>
          {doctor && !verified && (
            <Link to="/verification" role="menuitem" className="menu-item">
              <ShieldIcon /> {t("menu.verification")}
            </Link>
          )}
          {doctor && (
            <Link to="/about" role="menuitem" className="menu-item">
              <BookIcon /> {t("nav.about")}
            </Link>
          )}
          <button
            type="button"
            role="menuitem"
            className="menu-item"
            lang={lang === "ar" ? "en" : "ar"}
            onClick={() => setLang(lang === "ar" ? "en" : "ar")}
          >
            <GlobeIcon /> {t("lang.switch")}
          </button>
          <hr />
          <button type="button" role="menuitem" className="menu-item danger" onClick={signOut}>
            <LogoutIcon /> {t("auth.signOut")}
          </button>
        </div>
      )}
    </div>
  );
}
